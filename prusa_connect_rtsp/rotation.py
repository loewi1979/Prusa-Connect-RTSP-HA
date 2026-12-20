"""Select where camera rotation is applied."""


class Rotation:
    def __init__(self, mode="LOCAL", angle=0):
        if mode not in ("LOCAL", "PRUSA") or angle not in (0, 90, 180, 270):
            raise ValueError("Invalid rotation mode or angle")
        self.mode = mode
        self.angle = angle

    @property
    def prusa_angle(self):
        return self.angle if self.mode == "PRUSA" else 0

    def apply(self, frame, cv2):
        if self.mode == "PRUSA" or self.angle == 0:
            return frame
        codes = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180,
                 270: cv2.ROTATE_90_COUNTERCLOCKWISE}
        return cv2.rotate(frame, codes[self.angle])
