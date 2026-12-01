import cv2
import numpy as np

cap = cv2.VideoCapture(
    "/home/usuario/embebidos/laboratorios/Laboratorios/Labo9/bousing.mp4"
)

if not cap.isOpened():
    print("Error al abrir el video")
    raise SystemExit

background = cv2.createBackgroundSubtractorMOG2(
    history=500,
    varThreshold=25,
    detectShadows=True
)

kernel = np.ones((5, 5), np.uint8)

while True:

    ret, frame = cap.read()

    if not ret:
        break

    mask = background.apply(frame)

    _, mask = cv2.threshold(
        mask,
        200,
        255,
        cv2.THRESH_BINARY
    )

    mask = cv2.morphologyEx(
        mask,
        cv2.MORPH_OPEN,
        kernel
    )

    mask = cv2.morphologyEx(
        mask,
        cv2.MORPH_CLOSE,
        kernel
    )

    contours, _ = cv2.findContours(
        mask,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE
    )

    resultado = np.zeros_like(frame)

    for contour in contours:

        area = cv2.contourArea(contour)

        if area > 500:

            perimetro = cv2.arcLength(contour, True)

            if perimetro == 0:
                continue

            circularidad = (
                4 * np.pi * area / (perimetro * perimetro)
            )

            if circularidad > 0.65:

                cv2.drawContours(
                    resultado,
                    [contour],
                    -1,
                    (0, 255, 0),
                    2
                )

    cv2.imshow(
        "Contornos de pelotas en movimiento",
        resultado
    )

    if cv2.waitKey(30) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()