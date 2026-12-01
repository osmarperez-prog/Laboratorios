import cv2
import numpy as np
import math

IMAGEN_PATH = 'figuras.png'

# --- Preprocesamiento ---
def preprocesar_imagen(img):
    img_med = cv2.medianBlur(img, 5)
    img_suave = cv2.GaussianBlur(img_med, (5, 5), 0)
    return img_suave

# --- Deteccion de fondo y colores ---
def detectar_fondo_y_primer_plano(lab_img):
    borde_pixeles = np.vstack([
        lab_img[0, :, :], lab_img[-1, :, :],
        lab_img[:, 0, :], lab_img[:, -1, :]
    ])
    fondo_lab = np.median(borde_pixeles, axis=0).astype(np.float32)

    dist_fondo = np.linalg.norm(lab_img.astype(np.float32) - fondo_lab, axis=2)
    mascara_objetos = (dist_fondo > 15.0).astype(np.uint8) * 255

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mascara_objetos = cv2.morphologyEx(mascara_objetos, cv2.MORPH_OPEN, kernel)
    return mascara_objetos

def descubrir_colores_hsv(hsv_img, mascara_objetos):
    pixeles_hsv = hsv_img[mascara_objetos == 255]
    if len(pixeles_hsv) == 0:
        return []

    h_bin = (pixeles_hsv[:, 0] // 6).astype(np.int32)
    s_bin = (pixeles_hsv[:, 1] // 35).astype(np.int32)
    v_bin = (pixeles_hsv[:, 2] // 45).astype(np.int32)

    claves = h_bin * 10000 + s_bin * 100 + v_bin
    unicos, conteos = np.unique(claves, return_counts=True)

    min_pixeles = int(hsv_img.shape[0] * hsv_img.shape[1] * 0.0025)
    orden = np.argsort(-conteos)

    colores = []
    for idx in orden:
        if conteos[idx] < min_pixeles:
            break

        pts = pixeles_hsv[claves == unicos[idx]]

        ang = pts[:, 0].astype(np.float32) * (2.0 * np.pi / 180.0)
        h_medio = (math.degrees(math.atan2(np.mean(np.sin(ang)), np.mean(np.cos(ang)))) / 2.0) % 180.0
        s_medio = float(np.median(pts[:, 1]))
        v_medio = float(np.median(pts[:, 2]))

        duplicado = False
        for c in colores:
            dh = min(abs(h_medio - c["h"]), 180.0 - abs(h_medio - c["h"]))
            ds = abs(s_medio - c["s"])
            dv = abs(v_medio - c["v"])
            if dh <= 10 and ds <= 45 and dv <= 55:
                duplicado = True
                break

        if not duplicado:
            colores.append({
                "h": h_medio,
                "s": s_medio,
                "v": v_medio,
                "pixeles": int(conteos[idx])
            })

    return colores

# --- Clasificacion de color ---
def nombrar_color_hsv(h, s, v):
    if v < 50:
        return "NEGRO"
    if s < 35:
        return "BLANCO" if v > 200 else "GRIS"

    if h <= 8 or h >= 170:
        if s >= 205:
            return "ROJO"
        elif s >= 140:
            return "ROJO CORAL"
        else:
            return "ROSADO"
    elif 8 < h <= 18:
        return "NARANJA"
    elif 18 < h <= 35:
        return "AMARILLO"
    elif 35 < h <= 82:
        return "VERDE"
    elif 82 < h <= 102:
        return "CELESTE"
    elif 102 < h <= 125:
        return "AZUL"
    elif 125 < h <= 155:
        return "MORADO"
    else:
        return "MAGENTA"

# --- Clasificacion geometrica ---
def clasificar_geometria(cnt):
    area = cv2.contourArea(cnt)
    perimetro = cv2.arcLength(cnt, True)
    if perimetro <= 0:
        return None

    epsilon = 0.02 * perimetro
    approx = cv2.approxPolyDP(cnt, epsilon, True)
    vertices = len(approx)

    x, y, w, h_box = cv2.boundingRect(approx)
    if w == 0 or h_box == 0:
        return None
    aspect_ratio = float(w) / float(h_box)

    hull = cv2.convexHull(cnt)
    area_hull = cv2.contourArea(hull)
    solidez = area / area_hull if area_hull > 0 else 0.0
    circularidad = (4.0 * math.pi * area) / (perimetro * perimetro)

    if vertices == 3:
        forma = "TRIANGULO"
        detalle = f"V:3"
    elif vertices == 4:
        if 0.88 <= aspect_ratio <= 1.15 and solidez >= 0.88:
            forma = "CUADRADO"
        else:
            forma = "RECTANGULO"
        detalle = f"V:4 | AR:{aspect_ratio:.2f}"
    elif vertices == 5:
        forma = "PENTAGONO"
        detalle = f"V:5"
    elif vertices == 6:
        forma = "HEXAGONO"
        detalle = f"V:6"
    elif circularidad >= 0.82 and solidez >= 0.90:
        forma = "CIRCULO"
        detalle = f"Circ:{circularidad:.2f}"
    else:
        forma = f"POLIGONO ({vertices}V)"
        detalle = f"V:{vertices}"

    return {
        "forma": forma,
        "detalle": detalle,
        "approx": approx,
        "vertices": vertices,
        "bbox": (x, y, w, h_box),
        "aspect_ratio": aspect_ratio,
        "circularidad": circularidad,
        "area": area
    }

# --- Dibujo de etiquetas ---
def dibujar_texto_legible(img, texto, pos, escala=0.52, color=(255, 255, 255)):
    cv2.putText(img, texto, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, texto, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, color, 1, cv2.LINE_AA)

# --- Programa principal ---
def main():
    # Carga y preprocesamiento
    frame = cv2.imread(IMAGEN_PATH)
    if frame is None:
        print(f"Error: No se pudo cargar la imagen '{IMAGEN_PATH}'.")
        return

    alto_img, ancho_img = frame.shape[:2]

    frame_suave = preprocesar_imagen(frame)
    hsv = cv2.cvtColor(frame_suave, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(frame_suave, cv2.COLOR_BGR2LAB)

    # Mapeo de colores
    mascara_objetos = detectar_fondo_y_primer_plano(lab)
    colores_detectados = descubrir_colores_hsv(hsv, mascara_objetos)

    print("============================================================")
    print(f" FASE 1: COLORES DESCUBIERTOS AUTOMATICAMENTE ({len(colores_detectados)})")
    print("============================================================")
    for idx, c in enumerate(colores_detectados, start=1):
        nombre_preliminar = nombrar_color_hsv(c["h"], c["s"], c["v"])
        print(f"  Color {idx}: H={c['h']:5.1f} | S={c['s']:5.1f} | V={c['v']:5.1f} -> {nombre_preliminar}")

    if not colores_detectados:
        print("No se detectaron colores diferenciados del fondo.")
        return

    # Distancia cromatica por pixel
    h_img = hsv[:, :, 0].astype(np.float32)
    s_img = hsv[:, :, 1].astype(np.float32)
    v_img = hsv[:, :, 2].astype(np.float32)

    distancias_por_color = []
    for c in colores_detectados:
        dh = np.minimum(np.abs(h_img - c["h"]), 180.0 - np.abs(h_img - c["h"]))
        ds = np.abs(s_img - c["s"])
        dv = np.abs(v_img - c["v"])
        dist = np.sqrt((dh / 10.0) ** 2 + (ds / 35.0) ** 2 + (dv / 50.0) ** 2)
        distancias_por_color.append(dist)

    color_mas_cercano = np.argmin(np.stack(distancias_por_color, axis=0), axis=0)

    kernel_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    kernel_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    kernel_borde = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

    resultado_frame = frame.copy()
    bordes_totales = np.zeros((alto_img, ancho_img), dtype=np.uint8)
    total_figuras = 0

    print("\n============================================================")
    print(" FASE 2: CONTRASTE MAXIMO POR COLOR, CANNY Y GEOMETRIA")
    print("============================================================")

    # Segmentacion, Canny y geometria por color
    for i, c in enumerate(colores_detectados):
        dist_c = distancias_por_color[i]

        mapa_contraste = np.clip((1.0 - dist_c) * 255.0, 0, 255).astype(np.uint8)
        mapa_contraste[(mascara_objetos == 0) | (color_mas_cercano != i)] = 0

        if np.max(mapa_contraste) == 0:
            continue

        mapa_contraste = cv2.normalize(mapa_contraste, None, 0, 255, cv2.NORM_MINMAX)
        _, mascara_bin = cv2.threshold(mapa_contraste, 100, 255, cv2.THRESH_BINARY)

        mascara_bin = cv2.morphologyEx(mascara_bin, cv2.MORPH_OPEN, kernel_open)
        mascara_bin = cv2.morphologyEx(mascara_bin, cv2.MORPH_CLOSE, kernel_close)

        capa_suave = cv2.GaussianBlur(mascara_bin, (3, 3), 0)
        bordes_canny = cv2.Canny(capa_suave, 50, 150)
        bordes_cerrados = cv2.morphologyEx(bordes_canny, cv2.MORPH_CLOSE, kernel_borde)

        bordes_totales = cv2.bitwise_or(bordes_totales, bordes_canny)

        contornos, _ = cv2.findContours(bordes_cerrados, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)

        for cnt in contornos:
            if cv2.contourArea(cnt) < 800:
                continue

            mask_cnt = np.zeros((alto_img, ancho_img), dtype=np.uint8)
            cv2.drawContours(mask_cnt, [cnt], -1, 255, -1)
            if cv2.mean(mascara_bin, mask=mask_cnt)[0] < 180:
                continue

            geo = clasificar_geometria(cnt)
            if geo is None:
                continue

            M = cv2.moments(cnt)
            if M["m00"] == 0:
                continue
            cx = int(M["m10"] / M["m00"])
            cy = int(M["m01"] / M["m00"])

            mask_nucleo = cv2.erode(mask_cnt, kernel_close, iterations=1)
            if cv2.countNonZero(mask_nucleo) == 0:
                mask_nucleo = mask_cnt

            pts_h = hsv[:, :, 0][mask_nucleo == 255]
            pts_s = hsv[:, :, 1][mask_nucleo == 255]
            pts_v = hsv[:, :, 2][mask_nucleo == 255]

            ang_f = pts_h.astype(np.float32) * (2.0 * np.pi / 180.0)
            h_exacto = int(round((math.degrees(math.atan2(np.mean(np.sin(ang_f)), np.mean(np.cos(ang_f)))) / 2.0) % 180.0))
            s_exacto = int(round(np.median(pts_s)))
            v_exacto = int(round(np.median(pts_v)))
            nombre_color = nombrar_color_hsv(h_exacto, s_exacto, v_exacto)

            total_figuras += 1
            print(f"Figura {total_figuras}: Centro ({cx}, {cy}) | Mapeo HSV exacto: H={h_exacto}, S={s_exacto}, V={v_exacto}")
            print(f"       Geometria: {geo['forma']} ({geo['vertices']} vertices, AR={geo['aspect_ratio']:.2f}, Circ={geo['circularidad']:.2f})")
            print(f"       Resultado: {geo['forma']} {nombre_color}\n")

            cv2.drawContours(resultado_frame, [cnt], -1, (0, 0, 0), 4)
            cv2.drawContours(resultado_frame, [cnt], -1, (0, 255, 0), 2)

            if geo["forma"] != "CIRCULO":
                for p in geo["approx"]:
                    px, py = int(p[0][0]), int(p[0][1])
                    cv2.circle(resultado_frame, (px, py), 4, (255, 0, 255), -1)
            cv2.circle(resultado_frame, (cx, cy), 4, (0, 0, 0), -1)
            cv2.circle(resultado_frame, (cx, cy), 2, (255, 255, 255), -1)

            tx = max(10, min(cx - 85, ancho_img - 210))
            ty = max(25, min(cy - 12, alto_img - 45))

            dibujar_texto_legible(resultado_frame, f"{geo['forma']} {nombre_color}", (tx, ty), 0.50, (0, 255, 255))
            dibujar_texto_legible(resultado_frame, f"H:{h_exacto} S:{s_exacto} V:{v_exacto}", (tx, ty + 20), 0.46, (255, 255, 255))
            dibujar_texto_legible(resultado_frame, geo["detalle"], (tx, ty + 38), 0.45, (180, 255, 180))

    # Visualizacion
    print(f"Deteccion completada con exito. Total de figuras identificadas: {total_figuras}")

    cv2.imshow("Ejercicio 8 - Bordes Exactos y Mapeo HSV", resultado_frame)
    cv2.imshow("Bordes Canny (Contraste Maximo Independiente por Color)", bordes_totales)
    cv2.waitKey(0)
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()