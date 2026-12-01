import cv2
import numpy as np
import serial
import math

# --- Perfiles de figuras ---
PERFILES_FIGURAS = {
    "1": {
        "nombre": "Triangulo Amarillo",
        "tipo": "triangulo",
        "matices": [19, 19, 20],
        "margen_h": 7,
        "color_bgr": (0, 255, 255)
    },
    "2": {
        "nombre": "Cuadrado Rojo",
        "tipo": "cuadrado",
        "matices": [1, 2, 3],
        "margen_h": 7,
        "color_bgr": (0, 0, 255)
    },
    "3": {
        "nombre": "Circulo Azul",
        "tipo": "circulo",
        "matices": [108, 107, 106],
        "margen_h": 10,
        "color_bgr": (255, 120, 0)
    }
}

# --- Preprocesamiento ---
def gray_world_balance(bgr):
    result = bgr.astype(np.float32)
    means = result.reshape(-1, 3).mean(axis=0)
    gray = means.mean()
    gains = gray / np.maximum(means, 1e-6)
    result *= gains[None, None, :]
    return np.clip(result, 0, 255).astype(np.uint8)

def aplicar_clahe_lab(frame):
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_eq = clahe.apply(l)
    lab_eq = cv2.merge((l_eq, a, b))
    return cv2.cvtColor(lab_eq, cv2.COLOR_LAB2BGR)

def preprocesar_frame(frame):
    frame_gw = gray_world_balance(frame)
    frame_eq = aplicar_clahe_lab(frame_gw)
    frame_med = cv2.medianBlur(frame_eq, 5)
    frame_gauss = cv2.GaussianBlur(frame_med, (5, 5), 0)
    return frame_gauss

# --- Segmentacion de color ---
def crear_mascara_color(hsv_frame, matices_objetivo, margen_h, s_min, v_min):
    min_h = min(matices_objetivo)
    max_h = max(matices_objetivo)

    lim_inf_h = min_h - margen_h
    lim_sup_h = max_h + margen_h
    s_max, v_max = 255, 255

    if lim_inf_h < 0:
        m1 = cv2.inRange(hsv_frame, np.array([0, s_min, v_min]), np.array([min(179, lim_sup_h), s_max, v_max]))
        m2 = cv2.inRange(hsv_frame, np.array([180 + lim_inf_h, s_min, v_min]), np.array([179, s_max, v_max]))
        mascara = cv2.bitwise_or(m1, m2)
    elif lim_sup_h > 179:
        m1 = cv2.inRange(hsv_frame, np.array([max(0, lim_inf_h), s_min, v_min]), np.array([179, s_max, v_max]))
        m2 = cv2.inRange(hsv_frame, np.array([0, s_min, v_min]), np.array([lim_sup_h - 180, s_max, v_max]))
        mascara = cv2.bitwise_or(m1, m2)
    else:
        mascara = cv2.inRange(hsv_frame, np.array([lim_inf_h, s_min, v_min]), np.array([lim_sup_h, s_max, v_max]))

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    mascara = cv2.morphologyEx(mascara, cv2.MORPH_OPEN, kernel, iterations=1)
    mascara = cv2.morphologyEx(mascara, cv2.MORPH_CLOSE, kernel, iterations=2)

    contornos, jerarquia = cv2.findContours(mascara, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    mascara_rellena = np.zeros_like(mascara)
    if jerarquia is not None:
        for i, _ in enumerate(contornos):
            if jerarquia[0][i][3] == -1:
                cv2.drawContours(mascara_rellena, contornos, i, 255, -1)

    return mascara_rellena

# --- Validacion geometrica ---
def validar_forma(contorno, tipo_esperado, bordes_canny):
    area = cv2.contourArea(contorno)
    if area < 900:
        return False, None, None

    hull = cv2.convexHull(contorno)
    area_hull = cv2.contourArea(hull)
    solidez = area / area_hull if area_hull > 0 else 0
    if solidez < 0.78:
        return False, None, None

    perimetro = cv2.arcLength(contorno, True)
    if perimetro <= 0:
        return False, None, None

    epsilon = 0.03 * perimetro
    approx = cv2.approxPolyDP(contorno, epsilon, True)
    vertices = len(approx)

    x, y, w, h = cv2.boundingRect(approx)
    if h == 0 or w == 0:
        return False, None, None
    aspect_ratio = float(w) / float(h)

    roi_bordes = bordes_canny[max(0, y - 4):y + h + 4, max(0, x - 4):x + w + 4]
    if cv2.countNonZero(roi_bordes) < 20:
        return False, None, None

    circularidad = (4.0 * math.pi * area) / (perimetro * perimetro)

    if tipo_esperado == "triangulo":
        if vertices == 3:
            return True, approx, (x, y, w, h)

    elif tipo_esperado == "cuadrado":
        if vertices == 4 and 0.72 <= aspect_ratio <= 1.35 and solidez >= 0.82:
            return True, approx, (x, y, w, h)

    elif tipo_esperado == "circulo":
        if vertices >= 5 and circularidad >= 0.72 and solidez >= 0.82:
            return True, approx, (x, y, w, h)

    return False, None, None

# --- Filtro de Kalman ---
def inicializar_kalman():
    kalman = cv2.KalmanFilter(4, 2)
    kalman.measurementMatrix = np.array([[1, 0, 0, 0],
                                         [0, 1, 0, 0]], np.float32)
    kalman.transitionMatrix = np.array([[1, 0, 1, 0],
                                        [0, 1, 0, 1],
                                        [0, 0, 1, 0],
                                        [0, 0, 0, 1]], np.float32)
    kalman.processNoiseCov = np.eye(4, dtype=np.float32) * 0.03
    kalman.measurementNoiseCov = np.eye(2, dtype=np.float32) * 0.5
    return kalman

def reiniciar_estado_kalman(kalman, cx, cy):
    kalman.statePre = np.array([[np.float32(cx)], [np.float32(cy)], [0.0], [0.0]], np.float32)
    kalman.statePost = np.array([[np.float32(cx)], [np.float32(cy)], [0.0], [0.0]], np.float32)

# --- Programa principal ---
def main():
    # Seleccion de objetivo
    print("=== LAB 9 EJERCICIO 5: SEGUIDOR DE FIGURAS (SOLO GIRO EN EJE) ===")
    print("1: Triangulo Amarillo (H: 19, 19, 20)")
    print("2: Cuadrado Rojo      (H: 1, 2, 3)")
    print("3: Circulo Azul       (H: 108, 107, 106)")
    print("4: Cualquiera de las 3 figuras")
    opcion = input("Seleccione objetivo (1/2/3/4): ").strip()

    if opcion in PERFILES_FIGURAS:
        perfiles_activos = [PERFILES_FIGURAS[opcion]]
    elif opcion == "4":
        perfiles_activos = list(PERFILES_FIGURAS.values())
    else:
        print("Opcion invalida.")
        return

    # Inicializacion de camara y filtros
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Error al abrir la camara.")
        return

    ret, frame_init = cap.read()
    if not ret:
        print("No se pudo leer el primer frame.")
        return

    alto_cam, ancho_cam = frame_init.shape[:2]
    centro_cam_x = ancho_cam // 2
    zona_central_px = 45

    sustractor_mog2 = cv2.createBackgroundSubtractorMOG2(
        history=200, varThreshold=40, detectShadows=True
    )
    kernel_mog2 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    usar_filtro_movimiento = False

    kalman = inicializar_kalman()
    kalman_inicializado = False
    frames_oculto = 0
    max_oculto = 20

    s_dinamico, v_dinamico = 85, 75

    # Conexion UART
    print("Iniciando comunicacion UART con Tiva C (/dev/ttyACM0)...")
    try:
        uart = serial.Serial('/dev/ttyACM0', 115200, timeout=0.01)
    except Exception as e:
        print(f"Error fatal al abrir UART: {e}")
        cap.release()
        return

    print("Listo. Teclas: [m] alternar MOG2 estricto/hibrido | [q/ESC] salir.")

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # Preprocesamiento y bordes
            frame_suave = preprocesar_frame(frame)
            hsv = cv2.cvtColor(frame_suave, cv2.COLOR_BGR2HSV)
            gris = cv2.cvtColor(frame_suave, cv2.COLOR_BGR2GRAY)
            bordes_canny = cv2.Canny(gris, 60, 150)

            # Sustraccion de fondo
            tasa_aprendizaje = 0.03 if frames_oculto == 0 else 0.01
            fg_mask = sustractor_mog2.apply(frame_suave, learningRate=tasa_aprendizaje)
            _, fg_mask = cv2.threshold(fg_mask, 200, 255, cv2.THRESH_BINARY)
            fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel_mog2, iterations=1)
            fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_DILATE, kernel_mog2, iterations=2)

            # Deteccion de objetivo
            prediccion = kalman.predict()
            pred_x, pred_y = int(prediccion[0][0]), int(prediccion[1][0])

            mejor_candidato = None
            mejor_area = 0
            mascara_debug = np.zeros(frame.shape[:2], dtype=np.uint8)

            for perfil in perfiles_activos:
                mascara_color = crear_mascara_color(
                    hsv, perfil["matices"], perfil["margen_h"], s_dinamico, v_dinamico
                )

                if usar_filtro_movimiento:
                    mascara_trabajo = cv2.bitwise_and(mascara_color, fg_mask)
                else:
                    mascara_trabajo = mascara_color

                mascara_debug = cv2.bitwise_or(mascara_debug, mascara_trabajo)
                contornos, _ = cv2.findContours(mascara_trabajo, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                contornos = sorted(contornos, key=cv2.contourArea, reverse=True)

                for cnt in contornos:
                    valido, approx, bbox = validar_forma(cnt, perfil["tipo"], bordes_canny)
                    if valido:
                        area = cv2.contourArea(cnt)
                        if area > mejor_area:
                            mejor_area = area
                            mejor_candidato = (cnt, approx, bbox, perfil)
                        break

            # Seguimiento y oclusion
            objetivo_detectado = False
            delta_x = 0
            en_centro = False

            if mejor_candidato is not None:
                cnt, approx, (x, y, w, h), perfil = mejor_candidato
                M = cv2.moments(cnt)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])

                    if not kalman_inicializado or frames_oculto >= max_oculto:
                        reiniciar_estado_kalman(kalman, cx, cy)
                        pred_x, pred_y = cx, cy
                        kalman_inicializado = True
                    else:
                        kalman.correct(np.array([[np.float32(cx)], [np.float32(cy)]]))

                    objetivo_detectado = True
                    frames_oculto = 0
                    s_dinamico = min(115, s_dinamico + 2)
                    v_dinamico = min(105, v_dinamico + 2)

                    delta_x = pred_x - centro_cam_x
                    en_centro = abs(delta_x) <= zona_central_px

                    color_dibujo = perfil["color_bgr"]
                    cv2.drawContours(frame, [approx], 0, color_dibujo, 3)
                    cv2.rectangle(frame, (x, y), (x + w, y + h), (255, 255, 255), 1)
                    cv2.circle(frame, (cx, cy), 5, (0, 255, 0), -1)
                    cv2.circle(frame, (pred_x, pred_y), 5, (0, 0, 255), -1)
                    cv2.line(frame, (centro_cam_x, pred_y), (pred_x, pred_y), (0, 255, 255), 2)
                    cv2.putText(frame, perfil["nombre"], (x, max(20, y - 10)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, color_dibujo, 2)

            if not objetivo_detectado:
                frames_oculto += 1
                s_dinamico = max(55, s_dinamico - 3)
                v_dinamico = max(45, v_dinamico - 3)

                if kalman_inicializado and frames_oculto < max_oculto:
                    delta_x = pred_x - centro_cam_x
                    en_centro = abs(delta_x) <= zona_central_px
                    cv2.circle(frame, (pred_x, pred_y), 8, (0, 165, 255), -1)
                    cv2.line(frame, (centro_cam_x, pred_y), (pred_x, pred_y), (0, 165, 255), 2)
                    cv2.putText(frame, "OCLUSION TEMPORAL: Prediciendo", (10, 30),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 165, 255), 2)
                else:
                    delta_x = 0
                    cv2.putText(frame, "BUSCANDO FIGURA...", (10, 30),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 255), 2)

            # Envio UART
            if objetivo_detectado or (kalman_inicializado and frames_oculto < max_oculto):
                telemetria = f"X:{delta_x},Z:30,T:30\r\n"
            else:
                telemetria = "X:0,Z:0,T:0\r\n"

            uart.write(telemetria.encode('ascii'))

            if uart.in_waiting > 0:
                eco_tiva = uart.readline().decode('ascii', errors='ignore').strip()
                if eco_tiva:
                    cv2.putText(frame, f"TIVA: {eco_tiva}", (10, alto_cam - 65),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)

            # Visualizacion
            cv2.line(frame, (centro_cam_x, 0), (centro_cam_x, alto_cam), (255, 255, 0), 1)
            modo_txt = "MOG2 ESTRICTO" if usar_filtro_movimiento else "HIBRIDO (Color+Forma+Canny)"
            if objetivo_detectado:
                cv2.putText(frame, f"Delta X: {delta_x} px | {modo_txt}", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

            if en_centro:
                cv2.putText(frame, "Object Detected", (ancho_cam - 210, alto_cam - 20),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

            cv2.putText(frame, f"UART -> {telemetria.strip()}", (10, alto_cam - 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 100, 255), 2)
            cv2.putText(frame, f"S_min:{s_dinamico} V_min:{v_dinamico} | [m] Modo MOG2", (10, alto_cam - 18),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)

            cv2.imshow("Lab 9 Ej 5 - Tracker (Solo Giro)", frame)
            cv2.imshow("Mascara Activa", mascara_debug)
            cv2.imshow("Sustraccion Fondo MOG2", fg_mask)

            tecla = cv2.waitKey(1) & 0xFF
            if tecla == ord('m') or tecla == ord('M'):
                usar_filtro_movimiento = not usar_filtro_movimiento
            elif tecla == 27 or tecla == ord('q') or tecla == ord('Q'):
                break

    # Cierre
    finally:
        if 'uart' in locals() and uart.is_open:
            uart.write(b"X:0,Z:0,T:0\r\n")
            uart.close()
        cap.release()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    main()