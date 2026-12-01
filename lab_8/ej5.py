import cv2
import numpy as np

foto = cv2.imread('foto5.jpeg')

if foto is None:
    foto = np.zeros((400, 600, 3), dtype=np.uint8)
    cv2.rectangle(foto, (50, 50), (200, 200), (255, 255, 255), -1)
    cv2.circle(foto, (350, 150), 80, (255, 255, 255), -1)
    cv2.rectangle(foto, (430, 250), (560, 360), (255, 255, 255), -1)
    print("Sin imagen, usando prueba.")

gray = cv2.cvtColor(foto, cv2.COLOR_BGR2GRAY)

_, binario = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY_INV)

contours, hierarchy = cv2.findContours(binario, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

print(f"Number of contours found: {len(contours)}")

output = foto.copy()
cv2.drawContours(
    output,       
    contours,     
    -1,           
    (0, 255, 0),  
    2             
)

cv2.imshow('Original', foto)
cv2.imshow('Binario', binario)
cv2.imshow('Contornos', output)

cv2.waitKey(0)
cv2.destroyAllWindows()

