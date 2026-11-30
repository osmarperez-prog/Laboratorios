from pathlib import Path

import cv2
import numpy as np


# Buscar la imagen en la carpeta de este programa.
IMAGEN = Path(__file__).resolve().parent / "monedas_2.jpg"


# FUNCION PARA DETECTAR Y CONTAR LAS MONEDAS

def detectar_monedas(imagen):

    # Redimensionar sin deformar.
    # Los parametros se ajustaron para 900 pixeles de ancho.
    alto, ancho = imagen.shape[:2]

    imagen = cv2.resize(
        imagen,
        (900, round(alto * 900 / ancho))
    )

    resultado = imagen.copy()

    # Convertir a escala de grises.
    gris = cv2.cvtColor(
        imagen,
        cv2.COLOR_BGR2GRAY
    )

    # Suavizar para reducir ruido y detalles internos.
    suavizada = cv2.GaussianBlur(
        gris,
        (9, 9),
        2
    )

    # Detectar circulos correspondientes a las monedas.
    circulos = cv2.HoughCircles(
        suavizada,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=120,
        param1=100,
        param2=40,
        minRadius=65,
        maxRadius=125
    )

    cantidad = 0

    if circulos is not None:

        # Redondear las coordenadas y los radios.
        circulos = np.round(circulos[0]).astype(int)

        # Contar los circulos encontrados.
        cantidad = len(circulos)

        for numero, (x, y, radio) in enumerate(
            circulos,
            start=1
        ):

            # Dibujar el borde de la moneda.
            cv2.circle(
                resultado,
                (x, y),
                radio,
                (0, 255, 0),
                3
            )

            # Marcar su centro.
            cv2.circle(
                resultado,
                (x, y),
                4,
                (0, 0, 255),
                -1
            )

            # Mostrar un numero sobre cada moneda.
            cv2.putText(
                resultado,
                str(numero),
                (x - 12, y - 15),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                (255, 0, 0),
                2
            )

    # Fondo negro para mostrar el total.
    cv2.rectangle(
        resultado,
        (0, 0),
        (900, 42),
        (0, 0, 0),
        -1
    )

    cv2.putText(
        resultado,
        f"Monedas detectadas: {cantidad}",
        (15, 29),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (255, 255, 255),
        2
    )

    return resultado, cantidad


# PROGRAMA PRINCIPAL

def main():

    imagen = cv2.imread(str(IMAGEN))

    if imagen is None:
        print(f"No se pudo leer la imagen: {IMAGEN}")
        return

    resultado, cantidad = detectar_monedas(imagen)

    print(f"Monedas detectadas: {cantidad}")
    print("Selecciona la ventana y pulsa una tecla para cerrar.")

    try:
        cv2.imshow("Conteo de monedas", resultado)
        cv2.waitKey(0)

    finally:
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()