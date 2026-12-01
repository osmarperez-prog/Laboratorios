import cv2
import numpy as np

def gray_world_balance(bgr):
    """
    Técnica clásica para corregir la temperatura de color (ej. luz cálida del aula).
    """
    result = bgr.astype(np.float32)
    means = result.reshape(-1, 3).mean(axis=0)
    gray = means.mean()
    gains = gray / np.maximum(means, 1e-6)
    result *= gains[None, None, :]
    return np.clip(result, 0, 255).astype(np.uint8)

def aplicar_clahe_lab(frame):
    """
    Aplica CLAHE solo a la Luminancia (L) en el espacio LAB para no alterar los colores.
    """
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_eq = clahe.apply(l)
    lab_eq = cv2.merge((l_eq, a, b))
    return cv2.cvtColor(lab_eq, cv2.COLOR_LAB2BGR)

def crear_mascara_robusta(hsv_frame, matices_objetivo, s_min, v_min):
    """
    Crea la máscara usando el Espectro Continuo y umbrales dinámicos (Auto-Calibrados).
    """
    min_h = min(matices_objetivo)
    max_h = max(matices_objetivo)
    
    lim_inf_h = min_h - 3
    lim_sup_h = max_h + 3
    
    s_max, v_max = 255, 255
    
    mascara_final = np.zeros(hsv_frame.shape[:2], dtype=np.uint8)
    
    # Manejo del "Wrap-around" en el cilindro HSV para el color rojo
    if lim_inf_h < 0:
        limite_inf_1 = np.array([0, s_min, v_min])
        limite_sup_1 = np.array([min(179, lim_sup_h), s_max, v_max])
        mascara1 = cv2.inRange(hsv_frame, limite_inf_1, limite_sup_1)

        limite_inf_2 = np.array([180 + lim_inf_h, s_min, v_min])
        limite_sup_2 = np.array([179, s_max, v_max])
        mascara2 = cv2.inRange(hsv_frame, limite_inf_2, limite_sup_2)
        mascara_final = cv2.bitwise_or(mascara1, mascara2)
        
    elif lim_sup_h > 179:
        limite_inf_1 = np.array([max(0, lim_inf_h), s_min, v_min])
        limite_sup_1 = np.array([179, s_max, v_max])
        mascara1 = cv2.inRange(hsv_frame, limite_inf_1, limite_sup_1)

        limite_inf_2 = np.array([0, s_min, v_min])
        limite_sup_2 = np.array([lim_sup_h - 180, s_max, v_max])
        mascara2 = cv2.inRange(hsv_frame, limite_inf_2, limite_sup_2)
        mascara_final = cv2.bitwise_or(mascara1, mascara2)
        
    else:
        limite_inf = np.array([lim_inf_h, s_min, v_min])
        limite_sup = np.array([lim_sup_h, s_max, v_max])
        mascara_final = cv2.inRange(hsv_frame, limite_inf, limite_sup)
        
    # --- REPARACIÓN GEOMÉTRICA ---
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    mascara_final = cv2.morphologyEx(mascara_final, cv2.MORPH_OPEN, kernel, iterations=1)
    mascara_final = cv2.morphologyEx(mascara_final, cv2.MORPH_CLOSE, kernel, iterations=2)
    
    # --- RELLENO DE AGUJEROS ---
    contornos, jerarquia = cv2.findContours(mascara_final, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    mascara_rellena = np.zeros_like(mascara_final)
    if jerarquia is not None:
        for i, cnt in enumerate(contornos):
            if jerarquia[0][i][3] == -1:
                cv2.drawContours(mascara_rellena, contornos, i, 255, -1)
                
    return mascara_rellena

def inicializar_kalman():
    """
    Inicializa el Filtro de Kalman de OpenCV.
    Estados: 4 (X, Y, Velocidad X, Velocidad Y).
    Mediciones: 2 (X, Y).
    """
    kalman = cv2.KalmanFilter(4, 2)
    
    # Matriz de Medición (H): Solo podemos medir la posición (X, Y)
    kalman.measurementMatrix = np.array([[1, 0, 0, 0], 
                                         [0, 1, 0, 0]], np.float32)
    
    # Matriz de Transición (F): Ecuaciones de la física básica (Posición nueva = Posición + Velocidad)
    kalman.transitionMatrix = np.array([[1, 0, 1, 0], 
                                        [0, 1, 0, 1], 
                                        [0, 0, 1, 0], 
                                        [0, 0, 0, 1]], np.float32)
    
    # Covarianza del Ruido del Proceso (Q): Ajusta la suavidad vs. la velocidad de respuesta
    kalman.processNoiseCov = np.eye(4, dtype=np.float32) * 0.03
    return kalman

def main():
    print("=== CONFIGURACIÓN DEL ROBOT SEGUIDOR ===")
    print("Seleccione la figura objetivo a seguir:")
    print("1: Triángulo")
    print("2: Cuadrado / Rectángulo")
    print("3: Círculo (Polígono > 5 lados)")
    
    opcion_figura = input("Opción (1/2/3): ").strip()
    
    try:
        matices = []
        print("\nIntroduce 3 valores 'H' (Hue). Sugerencia: Normal, Sombra, Brillo.")
        for i in range(3):
            val = int(input(f"Valor H {i+1} (0-179): "))
            matices.append(val)
    except ValueError:
        print("Error: Debes introducir números enteros.")
        return

    # Selección de Vértices
    if opcion_figura == "1":
        vertices_objetivo = [3]
        nombre_figura = "Triangulo"
    elif opcion_figura == "2":
        vertices_objetivo = [4]
        nombre_figura = "Cuadrado/Rect"
    else:
        vertices_objetivo = [5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15] 
        nombre_figura = "Circulo"

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Error al abrir cámara.")
        return

    _, frame_init = cap.read()
    alto_cam, ancho_cam = frame_init.shape[:2]
    centro_cam_x = ancho_cam // 2

    # --- INICIALIZACIÓN DE TECNOLOGÍAS AVANZADAS ---
    kalman = inicializar_kalman()
    frames_oculto = 0       # Cuántos frames lleva perdido el objetivo
    max_oculto = 30         # Si supera los 30 frames (1 seg), asumimos pérdida total
    
    # Auto-Calibración Dinámica de Iluminación
    s_dinamico = 80
    v_dinamico = 80

    print("\nIniciando Seguimiento Predictivo. Presiona 'Q' o 'ESC' para salir.")

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # 1. PREDICCIÓN DE KALMAN (Se ejecuta ANTES de buscar la imagen)
            prediccion = kalman.predict()
            pred_x, pred_y = int(prediccion[0][0]), int(prediccion[1][0])

            # 2. Pipeline Clásico (Normalización)
            frame_gw = gray_world_balance(frame)
            frame_eq = aplicar_clahe_lab(frame_gw)
            frame_blur = cv2.GaussianBlur(frame_eq, (5, 5), 0)
            hsv = cv2.cvtColor(frame_blur, cv2.COLOR_BGR2HSV)
            
            # 3. Máscara con Umbrales Dinámicos de Auto-Calibración
            mascara = crear_mascara_robusta(hsv, matices, s_dinamico, v_dinamico)

            # 4. Procesamiento Geométrico
            contornos, _ = cv2.findContours(mascara, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            objetivo_detectado = False

            for contorno in contornos:
                area = cv2.contourArea(contorno)
                if area > 800:
                    hull = cv2.convexHull(contorno)
                    hull_area = cv2.contourArea(hull)
                    solidity = area / hull_area if hull_area > 0 else 0
                    
                    if solidity < 0.80:
                        continue

                    perimetro = cv2.arcLength(contorno, True)
                    aproximacion = cv2.approxPolyDP(contorno, 0.03 * perimetro, True)
                    cantidad_vertices = len(aproximacion)

                    if cantidad_vertices in vertices_objetivo or (opcion_figura == "3" and cantidad_vertices > 4):
                        objetivo_detectado = True
                        
                        M = cv2.moments(contorno)
                        if M["m00"] != 0:
                            cx = int(M["m10"] / M["m00"])
                            cy = int(M["m01"] / M["m00"])
                            
                            # --- CORRECCIÓN DE KALMAN ---
                            # Le decimos al filtro dónde está realmente el objetivo hoy
                            medicion = np.array([[np.float32(cx)], [np.float32(cy)]])
                            kalman.correct(medicion)
                            
                            # Reiniciamos el contador de ocultamiento
                            frames_oculto = 0
                            
                            # --- AUTO-CALIBRACIÓN POSITIVA ---
                            # Si detectamos la forma perfecta, somos más estrictos con S y V
                            # para limpiar el ruido del fondo (Límite superior: 120)
                            s_dinamico = min(120, s_dinamico + 2)
                            v_dinamico = min(120, v_dinamico + 2)
                            
                            # Usamos la posición SUAVIZADA (Predicción de Kalman) para la telemetría, no la cruda
                            # Esto elimina por completo el "temblor" del PID
                            delta_x = pred_x - centro_cam_x
                            
                            # Interfaz Gráfica (Realidad)
                            cv2.drawContours(frame, [aproximacion], 0, (0, 255, 0), 3)
                            cv2.circle(frame, (cx, cy), 5, (0, 255, 0), -1) # Punto Real (Verde)
                            cv2.circle(frame, (pred_x, pred_y), 5, (0, 0, 255), -1) # Punto Kalman (Rojo)
                            
                            cv2.line(frame, (centro_cam_x, 0), (centro_cam_x, alto_cam), (255, 255, 0), 1)
                            cv2.line(frame, (centro_cam_x, pred_y), (pred_x, pred_y), (0, 255, 255), 2)
                            
                            texto_delta = f"Delta X (Smooth): {delta_x} px"
                            texto_area = f"Area (Proxy Z): {int(area)}"
                            
                            cv2.putText(frame, nombre_figura, (cx - 20, cy - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,0), 2)
                            cv2.putText(frame, texto_delta, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,255), 2)
                            cv2.putText(frame, texto_area, (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255,100,100), 2)
                            
                            break 

            if not objetivo_detectado:
                frames_oculto += 1
                
                # --- AUTO-CALIBRACIÓN NEGATIVA ---
                # Si perdimos el objetivo, bajamos los umbrales para buscar en la oscuridad y reflejos
                # (Límite inferior de 20 para no capturar el negro puro)
                s_dinamico = max(20, s_dinamico - 5)
                v_dinamico = max(20, v_dinamico - 5)
                
                # Si está perdido, pero Kalman todavía confía en la trayectoria...
                if frames_oculto < max_oculto:
                    # ¡DIBUJAMOS UN FANTASMA!
                    cv2.circle(frame, (pred_x, pred_y), 8, (0, 165, 255), -1) # Punto Naranja (Predicción)
                    cv2.putText(frame, "OCLUSION TEMPORAL: Prediciendo", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,165,255), 2)
                    
                    # La Tiva C seguirá recibiendo este delta_x predicho para no frenar bruscamente
                    delta_x = pred_x - centro_cam_x 
                    cv2.line(frame, (centro_cam_x, pred_y), (pred_x, pred_y), (0, 165, 255), 2)
                else:
                    cv2.putText(frame, "OBJETIVO PERDIDO COMPLETAMENTE", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,0,255), 2)

            # Para depurar la calibración automática, mostramos los valores actuales
            texto_calibracion = f"Auto-Calibracion -> S_min: {s_dinamico}, V_min: {v_dinamico}"
            cv2.putText(frame, texto_calibracion, (10, alto_cam - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,255,255), 1)

            cv2.imshow("Tracking con Kalman y Auto-Calibracion", frame)
            cv2.imshow("Filtro Adaptativo", mascara)

            tecla = cv2.waitKey(1) & 0xFF
            if tecla == 27 or tecla == ord('q') or tecla == ord('Q'):
                print("Salida solicitada por el usuario.")
                break
                
    finally:
        print("Cerrando puertos de video y liberando RAM...")
        cap.release()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    main()