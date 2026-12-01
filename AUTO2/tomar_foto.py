import cv2
import numpy as np

# Variable global para guardar la foto tomada
foto_capturada = None

def click_mouse(evento, x, y, flags, param):
    """
    Función de callback (Interrupción de software) que se dispara 
    cada vez que el mouse interactúa con la ventana gráfica.
    """
    global foto_capturada
    
    # Si el evento es un clic izquierdo del mouse
    if evento == cv2.EVENT_LBUTTONDOWN:
        # Extraemos el píxel exacto de la matriz BGR en la coordenada (Y, X)
        # Nota: NumPy usa (Fila, Columna) que equivale a (Y, X)
        bgr = foto_capturada[y, x]
        
        # Para convertir un solo píxel, creamos una mini-matriz de 1x1 y la pasamos a HSV
        mini_matriz = np.uint8([[bgr]])
        hsv = cv2.cvtColor(mini_matriz, cv2.COLOR_BGR2HSV)[0][0]
        
        # Extraemos RGB invirtiendo los índices
        rgb = (bgr[2], bgr[1], bgr[0])
        
        print(f"\n--- PIXEL SELECCIONADO ---")
        print(f"Coordenada : X={x}, Y={y}")
        print(f"Valor RGB  : {rgb}")
        print(f"Valor HSV  : H={hsv[0]}, S={hsv[1]}, V={hsv[2]}")
        print("--------------------------")
        print("Usa el valor 'H' (Matiz) para tu programa de seguimiento.")

def main():
    global foto_capturada
    
    # 1. Iniciar la cámara
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Error: No se pudo abrir la cámara.")
        return

    print("=== MODO DE CAPTURA ===")
    print("Apunta la cámara a tu figura objetivo.")
    print("Presiona la tecla 'c' para tomar la fotografía.")
    print("Presiona la tecla 'q' o 'ESC' para salir de forma segura.")

    try:
        # 2. Bucle de video en tiempo real
        while True:
            ret, frame = cap.read()
            if not ret:
                print("Error al leer la cámara.")
                break
                
            cv2.imshow("Camara en vivo (Presiona 'c' para capturar)", frame)
            
            tecla = cv2.waitKey(1) & 0xFF
            if tecla == ord('c'):
                # Clonamos el frame en memoria profunda para que no se sobreescriba
                foto_capturada = frame.copy()
                break
            elif tecla == 27 or tecla == ord('q') or tecla == ord('Q'):
                print("Salida solicitada por el usuario.")
                return

        # 3. Cerramos la ventana de captura en vivo
        cv2.destroyWindow("Camara en vivo (Presiona 'c' para capturar)")

        if foto_capturada is not None:
            print("\n=== MODO DE CALIBRACIÓN ===")
            print("Foto capturada con éxito.")
            print("Haz clic izquierdo sobre el color de la figura en la ventana.")
            print("Presiona la tecla 'q' o 'ESC' en la ventana para terminar.")

            # 4. Mostrar la foto estática y enlazar el mouse
            nombre_ventana = "Analizador de Pixeles"
            cv2.namedWindow(nombre_ventana)
            # Conecta la ventana con nuestra función 'click_mouse'
            cv2.setMouseCallback(nombre_ventana, click_mouse)
            
            # Bucle infinito para mantener la ventana abierta hasta presionar ESC/Q
            while True:
                cv2.imshow(nombre_ventana, foto_capturada)
                tecla = cv2.waitKey(1) & 0xFF
                if tecla == 27 or tecla == ord('q') or tecla == ord('Q'):
                    break
                    
    finally:
        # Esto asegura que la cámara se libere incluso si hay un error o se presiona Q
        print("Liberando recursos del hardware...")
        cap.release()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    main()