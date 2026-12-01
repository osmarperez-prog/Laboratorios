from pathlib import Path

import cv2
import numpy as np


# El video debe estar en la misma carpeta que este programa.
VIDEO = Path(__file__).resolve().parent / "bouncing.mp4.mp4"


# COLOCAR UN TITULO SOBRE UNA IMAGEN

def colocar_titulo(imagen, texto):
    copia = imagen.copy()

    cv2.rectangle(
        copia,
        (0, 0),
        (copia.shape[1], 30),
        (0, 0, 0),
        -1
    )

    cv2.putText(
        copia,
        texto,
        (10, 21),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (255, 255, 255),
        1,
        cv2.LINE_AA
    )

    return copia


# PROGRAMA PRINCIPAL

def main():

    video = cv2.VideoCapture(str(VIDEO))

    if not video.isOpened():
        print(f"No se pudo abrir el video: {VIDEO}")
        video.release()
        return

    # Crear los dos sustractores de fondo.
    # Cada uno aprende el fondo por separado.

    mog2 = cv2.createBackgroundSubtractorMOG2(
        history=500,
        varThreshold=16,
        detectShadows=False
    )

    knn = cv2.createBackgroundSubtractorKNN(
        history=500,
        dist2Threshold=400,
        detectShadows=False
    )

    # Ajustar la espera a la velocidad del video.
    fps = video.get(cv2.CAP_PROP_FPS)

    if np.isfinite(fps) and fps > 0:
        espera = max(1, round(1000 / fps))
    else:
        espera = 33

    ventana = "Comparacion de sustractores"

    cv2.namedWindow(ventana, cv2.WINDOW_NORMAL)

    print("Pulsa ESC en la ventana para salir.")

    try:
        while True:

            correcto, frame = video.read()

            if not correcto:
                print("Fin del video.")
                break

            # Reducir el tamaño sin deformar la imagen.
            alto, ancho = frame.shape[:2]

            nuevo_alto = max(
                1,
                round(alto * 320 / ancho)
            )

            frame = cv2.resize(
                frame,
                (320, nuevo_alto)
            )

            # Obtener las mascaras de primer plano.
            mascara_mog2 = mog2.apply(frame)
            mascara_knn = knn.apply(frame)

            # Conservar solamente lo señalado por cada mascara.
            resultado_mog2 = cv2.bitwise_and(
                frame,
                frame,
                mask=mascara_mog2
            )

            resultado_knn = cv2.bitwise_and(
                frame,
                frame,
                mask=mascara_knn
            )

            # Convertir las mascaras a tres canales
            # para unirlas con las imagenes de color.
            vista_mog2 = cv2.cvtColor(
                mascara_mog2,
                cv2.COLOR_GRAY2BGR
            )

            vista_knn = cv2.cvtColor(
                mascara_knn,
                cv2.COLOR_GRAY2BGR
            )

            # Primera fila: metodo MOG2.
            fila_mog2 = np.hstack((
                colocar_titulo(frame, "Original"),
                colocar_titulo(vista_mog2, "Mascara MOG2"),
                colocar_titulo(resultado_mog2, "Sin fondo: MOG2")
            ))

            # Segunda fila: metodo KNN.
            fila_knn = np.hstack((
                colocar_titulo(frame, "Original"),
                colocar_titulo(vista_knn, "Mascara KNN"),
                colocar_titulo(resultado_knn, "Sin fondo: KNN")
            ))

            # Mostrar ambos metodos en una sola ventana.
            comparacion = np.vstack((
                fila_mog2,
                fila_knn
            ))

            cv2.imshow(ventana, comparacion)

            # Salir con ESC.
            if cv2.waitKey(espera) & 0xFF == 27:
                break

            # Salir tambien al cerrar la ventana.
            if cv2.getWindowProperty(
                ventana,
                cv2.WND_PROP_VISIBLE
            ) < 1:
                break

    finally:
        video.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()