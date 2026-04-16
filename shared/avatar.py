"""
Avatar generation backends for steganographic credential images.

Each backend takes selfie bytes and returns a 640x640 RGB PIL Image.
The avatar replaces the selfie as the LSB carrier image.
"""

import hashlib
import io
from abc import ABC, abstractmethod

import numpy as np
from PIL import Image


# ---------------------------------------------------------------------------
# REGISTRY
# ---------------------------------------------------------------------------

_BACKENDS: dict[str, type["AvatarBackend"]] = {}


def register_backend(name: str):
    """Class decorator to register an avatar backend."""
    def decorator(cls):
        _BACKENDS[name] = cls
        return cls
    return decorator


def get_backend(name: str) -> "AvatarBackend":
    """Instantiate a registered backend by name."""
    if name not in _BACKENDS:
        raise ValueError(
            f"Unknown avatar backend '{name}'. "
            f"Available: {list(_BACKENDS.keys())}"
        )
    return _BACKENDS[name]()


def available_backends() -> list[str]:
    """Return names of all registered backends."""
    return list(_BACKENDS.keys())


# ---------------------------------------------------------------------------
# AVATAR STYLE PROOF
# ---------------------------------------------------------------------------

def build_avatar_style_proof(
    style: str,
    backend: str,
    selfie_bytes: bytes,
    avatar_img: Image.Image,
) -> dict:
    """
    Build the avatarStyleProof dict for inclusion in the VC.

    Hashes both the original selfie and the avatar pixel data so the
    Ed25519 signature covers the link between them.
    """
    selfie_digest = f"sha256:{hashlib.sha256(selfie_bytes).hexdigest()}"

    avatar_arr = np.array(avatar_img.convert("RGB"), dtype=np.uint8)
    avatar_digest = f"sha256:{hashlib.sha256(avatar_arr.tobytes()).hexdigest()}"

    return {
        "style": style,
        "backend": backend,
        "selfieDigest": selfie_digest,
        "avatarDigest": avatar_digest,
    }


# ---------------------------------------------------------------------------
# BASE CLASS
# ---------------------------------------------------------------------------

class AvatarBackend(ABC):
    """Abstract base class for avatar generation backends."""

    @abstractmethod
    async def generate(
        self,
        selfie_bytes: bytes,
        style: str,
        size: int = 640,
    ) -> Image.Image:
        """
        Generate an avatar image from selfie data.

        Returns PIL Image in RGB mode, size x size pixels.
        """
        ...

    @abstractmethod
    def supported_styles(self) -> list[str]:
        """Return list of style names this backend supports."""
        ...


# ---------------------------------------------------------------------------
# DICEBEAR BACKEND
# ---------------------------------------------------------------------------

@register_backend("dicebear")
class DiceBearBackend(AvatarBackend):
    """
    DiceBear API avatar generator.
    Deterministic: same selfie bytes -> same seed -> same avatar.
    No API key required.
    """

    BASE_URL = "https://api.dicebear.com/7.x"

    STYLES = [
        "adventurer",
        "avataaars",
        "big-ears",
        "lorelei",
        "micah",
        "notionists",
        "pixel-art",
    ]

    def supported_styles(self) -> list[str]:
        return self.STYLES

    async def generate(
        self,
        selfie_bytes: bytes,
        style: str = "avataaars",
        size: int = 640,
    ) -> Image.Image:
        if style not in self.STYLES:
            raise ValueError(
                f"DiceBear style '{style}' not supported. "
                f"Available: {self.STYLES}"
            )

        seed = hashlib.sha256(selfie_bytes).hexdigest()[:16]
        # Request 2x resolution for crisp downscale, with white background
        render_size = size * 2
        url = (
            f"{self.BASE_URL}/{style}/png"
            f"?seed={seed}&size={render_size}"
            f"&backgroundColor=b6e3f4,c0aede,d1d4f9,ffd5dc,ffdfbf"
        )

        import httpx
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()

        img = Image.open(io.BytesIO(resp.content))

        # Composite RGBA onto white background to avoid black fill
        if img.mode == "RGBA":
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[3])
            img = bg
        else:
            img = img.convert("RGB")

        # Downscale from 2x to target size for crisp edges
        if img.size != (size, size):
            img = img.resize((size, size), Image.LANCZOS)

        return img


# ---------------------------------------------------------------------------
# OPENCV CARTOON BACKEND (local fallback)
# ---------------------------------------------------------------------------

@register_backend("cartoon")
class CartoonBackend(AvatarBackend):
    """
    Local OpenCV cartoon filter. No internet required.
    Applies bilateral filtering + edge detection to create
    a cartoon version of the actual selfie.
    """

    STYLES = ["cartoon", "sketch", "oil-paint"]

    def supported_styles(self) -> list[str]:
        return self.STYLES

    async def generate(
        self,
        selfie_bytes: bytes,
        style: str = "cartoon",
        size: int = 640,
    ) -> Image.Image:
        import cv2

        if style not in self.STYLES:
            raise ValueError(
                f"Cartoon style '{style}' not supported. "
                f"Available: {self.STYLES}"
            )

        arr = np.frombuffer(selfie_bytes, dtype=np.uint8)
        img_bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)

        if img_bgr is None:
            raise ValueError("Cannot decode selfie image for cartoon filter")

        # Upscale to target size BEFORE filtering to preserve detail
        img_bgr = cv2.resize(img_bgr, (size, size), interpolation=cv2.INTER_LANCZOS4)

        if style == "cartoon":
            result = self._cartoon_filter(img_bgr)
        elif style == "sketch":
            result = self._sketch_filter(img_bgr)
        elif style == "oil-paint":
            result = self._oil_paint_filter(img_bgr)

        rgb = cv2.cvtColor(result, cv2.COLOR_BGR2RGB)
        return Image.fromarray(rgb, "RGB")

    @staticmethod
    def _cartoon_filter(img_bgr):
        """Bilateral filter + adaptive threshold edges — tuned for sharpness."""
        import cv2

        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        gray = cv2.medianBlur(gray, 3)
        edges = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
            cv2.THRESH_BINARY, blockSize=9, C=7,
        )
        color = img_bgr.copy()
        # Fewer passes with tighter sigma to keep detail crisp
        for _ in range(3):
            color = cv2.bilateralFilter(color, d=7, sigmaColor=50, sigmaSpace=50)
        edges_bgr = cv2.cvtColor(edges, cv2.COLOR_GRAY2BGR)
        return cv2.bitwise_and(color, edges_bgr)

    @staticmethod
    def _sketch_filter(img_bgr):
        """Pencil sketch effect with fine detail."""
        import cv2

        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        inv = cv2.bitwise_not(gray)
        blur = cv2.GaussianBlur(inv, (15, 15), sigmaX=0, sigmaY=0)
        sketch = cv2.divide(gray, 255 - blur, scale=256)
        return cv2.cvtColor(sketch, cv2.COLOR_GRAY2BGR)

    @staticmethod
    def _oil_paint_filter(img_bgr):
        """Moderate bilateral filter for painterly effect without losing detail."""
        import cv2

        result = img_bgr.copy()
        for _ in range(2):
            result = cv2.bilateralFilter(result, d=7, sigmaColor=40, sigmaSpace=40)
        return result


# ---------------------------------------------------------------------------
# MULTIAVATAR BACKEND
# ---------------------------------------------------------------------------

@register_backend("multiavatar")
class MultiavatarBackend(AvatarBackend):
    """
    Multiavatar API — 12 billion unique colorful avatars.
    Free, no API key. Deterministic per seed.
    """

    STYLES = ["default"]

    def supported_styles(self) -> list[str]:
        return self.STYLES

    async def generate(
        self,
        selfie_bytes: bytes,
        style: str = "default",
        size: int = 640,
    ) -> Image.Image:
        seed = hashlib.sha256(selfie_bytes).hexdigest()[:16]
        url = f"https://api.multiavatar.com/{seed}.png?apikey=Collecto"

        import httpx
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()

        img = Image.open(io.BytesIO(resp.content))

        if img.mode == "RGBA":
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[3])
            img = bg
        else:
            img = img.convert("RGB")

        if img.size != (size, size):
            img = img.resize((size, size), Image.LANCZOS)

        return img


# ---------------------------------------------------------------------------
# ROBOHASH BACKEND
# ---------------------------------------------------------------------------

@register_backend("robohash")
class RoboHashBackend(AvatarBackend):
    """
    RoboHash — robots, monsters, cats, and more.
    Free, no API key. 5 sets.
    """

    STYLES = ["robots", "monsters", "heads", "cats", "humans"]
    _SET_MAP = {
        "robots": "set1",
        "monsters": "set2",
        "heads": "set3",
        "cats": "set4",
        "humans": "set5",
    }

    def supported_styles(self) -> list[str]:
        return self.STYLES

    async def generate(
        self,
        selfie_bytes: bytes,
        style: str = "robots",
        size: int = 640,
    ) -> Image.Image:
        if style not in self.STYLES:
            raise ValueError(
                f"RoboHash style '{style}' not supported. "
                f"Available: {self.STYLES}"
            )

        seed = hashlib.sha256(selfie_bytes).hexdigest()[:16]
        set_id = self._SET_MAP[style]
        url = f"https://robohash.org/{seed}?set={set_id}&size={size}x{size}&bgset=bg1"

        import httpx
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()

        img = Image.open(io.BytesIO(resp.content))

        if img.mode == "RGBA":
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[3])
            img = bg
        else:
            img = img.convert("RGB")

        if img.size != (size, size):
            img = img.resize((size, size), Image.LANCZOS)

        return img


# ---------------------------------------------------------------------------
# BORING AVATARS BACKEND
# ---------------------------------------------------------------------------

@register_backend("boringavatars")
class BoringAvatarsBackend(AvatarBackend):
    """
    Boring Avatars — abstract geometric patterns.
    Free, no API key. Returns SVG, rasterized to PNG via Pillow.
    """

    STYLES = ["beam", "marble", "pixel", "sunset", "ring"]
    _COLORS = "264653,2a9d8f,e9c46a,f4a261,e76f51"

    def supported_styles(self) -> list[str]:
        return self.STYLES

    async def generate(
        self,
        selfie_bytes: bytes,
        style: str = "beam",
        size: int = 640,
    ) -> Image.Image:
        if style not in self.STYLES:
            raise ValueError(
                f"BoringAvatars style '{style}' not supported. "
                f"Available: {self.STYLES}"
            )

        seed = hashlib.sha256(selfie_bytes).hexdigest()[:16]
        url = (
            f"https://source.boringavatars.com/{style}/{size}/{seed}"
            f"?colors={self._COLORS}&square"
        )

        import httpx
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()

        content_type = resp.headers.get("content-type", "")

        if "svg" in content_type:
            # SVG response — rasterize with cairosvg if available, else Pillow fallback
            try:
                import cairosvg
                png_bytes = cairosvg.svg2png(
                    bytestring=resp.content, output_width=size, output_height=size,
                )
                img = Image.open(io.BytesIO(png_bytes))
            except ImportError:
                # Fallback: create a colored geometric pattern locally
                img = self._svg_fallback(seed, size)
        else:
            img = Image.open(io.BytesIO(resp.content))

        if img.mode == "RGBA":
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[3])
            img = bg
        else:
            img = img.convert("RGB")

        if img.size != (size, size):
            img = img.resize((size, size), Image.LANCZOS)

        return img

    @staticmethod
    def _svg_fallback(seed: str, size: int) -> Image.Image:
        """Generate a simple geometric avatar when cairosvg is not available."""
        colors = [
            (38, 70, 83), (42, 157, 143), (233, 196, 106),
            (244, 162, 97), (231, 111, 81),
        ]
        seed_int = int(seed[:8], 16)
        img = Image.new("RGB", (size, size), colors[seed_int % len(colors)])

        from PIL import ImageDraw
        draw = ImageDraw.Draw(img)
        for i in range(5):
            c = colors[(seed_int + i) % len(colors)]
            x = (seed_int * (i + 1) * 37) % size
            y = (seed_int * (i + 1) * 53) % size
            r = size // 4 + (seed_int * (i + 1)) % (size // 4)
            draw.ellipse([x - r, y - r, x + r, y + r], fill=c)

        return img
