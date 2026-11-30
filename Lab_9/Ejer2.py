import cv2


# CONFIGURACION

CAMARA = 0

# Ignorar movimientos demasiado pequeños.
AREA_MINIMA = 700

# Fotogramas iniciales para aprender el fondo.
APRENDIZAJE = 60


def main():

    camara = cv2.VideoCapture(CAMARA)

    if not camara.isOpened():
        print("No se pudo abrir la camara.")
        camara.release()
        return

    # Crear el sustractor de fondo.
    fondo = cv2.createBackgroundSubtractorMOG2(
        history=500,
        varThreshold=16,
        detectShadows=False
    )

    # Matriz para eliminar pequeños puntos de ruido.
    kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE,
        (3, 3)
    )

    contador = 0

    print("Mantén la camara fija y deja el fondo sin movimiento.")
    print("Pulsa ESC en la ventana para salir.")

    try:
        while True:

            correcto, frame = camara.read()

            if not correcto:
                print("Error al leer la camara.")
                break

            frame = cv2.resize(frame, (640, 480))

            # Suavizar para reducir ruido.
            suavizada = cv2.GaussianBlur(
                frame,
                (5, 5),
                0
            )

            # Separar el primer plano del fondo.
            mascara = fondo.apply(suavizada)

            mascara = cv2.morphologyEx(
                mascara,
                cv2.MORPH_OPEN,
                kernel
            )

            mascara = cv2.morphologyEx(
                mascara,
                cv2.MORPH_CLOSE,
                kernel
            )

            alto, ancho = frame.shape[:2]

            # Franja central de 40 pixeles de ancho.
            centro = ancho // 2
            limite_izquierdo = centro - 20
            limite_derecho = centro + 20

            detectado = False

            if contador < APRENDIZAJE:

                cv2.putText(
                    frame,
                    "Aprendiendo el fondo...",
                    (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 255),
                    2
                )

            else:

                contornos, _ = cv2.findContours(
                    mascara,
                    cv2.RETR_EXTERNAL,
                    cv2.CHAIN_APPROX_SIMPLE
                )

                for contorno in contornos:

                    if cv2.contourArea(contorno) < AREA_MINIMA:
                        continue

                    x, y, w, h = cv2.boundingRect(contorno)

                    # Comprobar si el objeto ocupa parte
                    # de la franja central.
                    cruza_centro = (
                        x <= limite_derecho
                        and x + w >= limite_izquierdo
                    )

                    if cruza_centro:
                        detectado = True
                        color = (0, 0, 255)
                    else:
                        color = (0, 255, 0)

                    cv2.rectangle(
                        frame,
                        (x, y),
                        (x + w, y + h),
                        color,
                        2
                    )

            contador += 1

            # Dibujar los limites de la zona central.
            cv2.line(
                frame,
                (limite_izquierdo, 0),
                (limite_izquierdo, alto - 1),
                (255, 255, 0),
                1
            )

            cv2.line(
                frame,
                (limite_derecho, 0),
                (limite_derecho, alto - 1),
                (255, 255, 0),
                1
            )

            if detectado:

                texto = "Object Detected"
                fuente = cv2.FONT_HERSHEY_SIMPLEX

                (ancho_texto, _), _ = cv2.getTextSize(
                    texto,
                    fuente,
                    0.7,
                    2
                )

                # Colocar el mensaje abajo a la derecha.
                cv2.putText(
                    frame,
                    texto,
                    (ancho - ancho_texto - 15, alto - 20),
                    fuente,
                    0.7,
                    (0, 0, 255),
                    2
                )

            cv2.imshow("Camara", frame)
            cv2.imshow("Mascara de movimiento", mascara)

            if cv2.waitKey(1) & 0xFF == 27:
                break

    finally:
        camara.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()