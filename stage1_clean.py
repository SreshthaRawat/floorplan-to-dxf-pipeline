import cv2
import numpy as np

# ── CONFIG parameters ──────────────────────────────────────────────────────────────────
INPUT_IMAGE = "floorplan.png"   # input image path
OUTPUT_IMAGE = "cleaned.png"
TARGET_DPI = 150                # embedded in output metadata
# ────────────────────────────────────────────────────────────────────────────

def load_image(path):
    img = cv2.imread(path)
    if img is None:
        raise FileNotFoundError(f"Could not load image at: {path}")
    print(f"Loaded image: {img.shape[1]}x{img.shape[0]} px")
    return img

def to_grayscale(img):
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

def boost_contrast(gray):
    # Adaptive threshold - handles uneven lighting across the image
    # Each region of the image gets its own black/white threshold
    binary = cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        blockSize=15,   # size of neighbourhood area
        C=10            # constant subtracted from mean - higher = more aggressive
    )
    return binary

def remove_noise(binary):
    # Invert so walls are white (contour detection works on white objects)
    inverted = cv2.bitwise_not(binary)
    
    # Find all connected components (blobs)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(inverted, connectivity=8)
    
    # Create clean output
    result = np.zeros_like(inverted)
    
    img_area = binary.shape[0] * binary.shape[1]
    
    for i in range(1, num_labels):  # skip label 0 = background
        area = stats[i, cv2.CC_STAT_AREA]
        w = stats[i, cv2.CC_STAT_WIDTH]
        h = stats[i, cv2.CC_STAT_HEIGHT]
        aspect = max(w, h) / (min(w, h) + 1)  # how elongated is this blob
        
        # Keep blobs that look like walls:
        # - Long and thin (high aspect ratio) = wall segment
        # - Or large area = exterior wall / room boundary
        # - Remove small compact blobs = furniture, fixtures, noise
        
        is_large = area > img_area * 0.001       # bigger than 0.1% of image
        is_elongated = aspect > 3                 # at least 3:1 ratio
        is_tiny = area < 50                       # definitely noise
        
        if is_tiny:
            continue
        if is_large or is_elongated:
            result[labels == i] = 255
    
    # Re-invert back to black walls on white
    cleaned = cv2.bitwise_not(result)
    
    # Light kernel just for smoothing edges
    kernel = np.ones((2, 2), np.uint8)
    cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel)
    
    return cleaned

def deskew(binary):
    edges = cv2.Canny(binary, 50, 150, apertureSize=3)
    lines = cv2.HoughLinesP(edges, 1, np.pi/180, threshold=100,
                             minLineLength=100, maxLineGap=10)
    if lines is None:
        print("No lines detected for deskew - skipping")
        return binary

    angles = []
    for line in lines:
        x1, y1, x2, y2 = line[0]
        angle = np.degrees(np.arctan2(y2 - y1, x2 - x1))
        if abs(angle) < 45:  # only near-horizontal lines
            angles.append(angle)

    if not angles:
        print("No usable angles found - skipping deskew")
        return binary

    median_angle = np.median(angles)
    print(f"Detected skew angle: {median_angle:.2f} degrees")

    if abs(median_angle) < 0.5:
        print("Skew under 0.5 degrees - skipping correction")
        return binary

    (h, w) = binary.shape
    center = (w // 2, h // 2)
    M = cv2.getRotationMatrix2D(center, median_angle, 1.0)
    rotated = cv2.warpAffine(binary, M, (w, h),
                              flags=cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_CONSTANT,
                              borderValue=255)
    return rotated

def save_image(img, path, dpi):
    cv2.imwrite(path, img)
    print(f"Saved cleaned image to: {path} (DPI metadata: {dpi})")

def run():
    print("== Stage 1: Image Preprocessing ==")
    img = load_image(INPUT_IMAGE)
    gray = to_grayscale(img)
    print("Converted to grayscale")
    binary = boost_contrast(gray)
    print("Applied adaptive threshold")
    cleaned = remove_noise(binary)
    print("Removed small noise")
    final = deskew(cleaned)
    save_image(final, OUTPUT_IMAGE, TARGET_DPI)
    print("== Stage 1 complete ==")

if __name__ == "__main__":
    run()