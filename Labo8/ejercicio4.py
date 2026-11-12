import cv2
import os

class Camara:
    def capturar(self):
        os.makedirs("Captures", exist_ok=True)
        cap = cv2.VideoCapture(0)
        n = 1

        while True:
            ok, img = cap.read()
            if not ok:
                break

            cv2.imshow("Camara", img)
            tecla = cv2.waitKey(1)

            if tecla == ord('f'):
                cv2.imwrite("Captures/image" + str(n) + ".jpg", img)
                print("Foto", n, "guardada")
                n += 1

            if tecla == 27:
                break

        cap.release()
        cv2.destroyAllWindows()

        if n > 1:
            self.cuadrantes(img)

    def cuadrantes(self, img):
        gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        gris = cv2.resize(gris, (400, 400))

        cv2.imshow("Gris", gris)
        cv2.imshow("1", gris[:200, :200])
        cv2.imshow("2", gris[:200, 200:])
        cv2.imshow("3", gris[200:, :200])
        cv2.imshow("4", gris[200:, 200:])

        cv2.waitKey(0)
        cv2.destroyAllWindows()

camara = Camara()
camara.capturar()