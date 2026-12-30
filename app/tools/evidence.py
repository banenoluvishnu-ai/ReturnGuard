import base64
import hashlib
import io
import re
from functools import lru_cache

from fastapi import HTTPException
from PIL import Image, ImageFilter, ImageOps, ImageStat

from app.config import DATA, env


@lru_cache
def storage():
    import boto3

    return boto3.client("s3", endpoint_url=env("S3_ENDPOINT"), region_name="us-east-1")


def clean_photo(value):
    if not value:
        return "", {}
    try:
        raw = base64.b64decode(value, validate=True)
        if len(raw) > 3145728:
            raise ValueError()
        with Image.open(io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP"]) as src:
            if (
                src.width * src.height > 16000000
                or min(src.size) < 32
                or getattr(src, "n_frames", 1) != 1
            ):
                raise ValueError()
            provenance = bool(
                re.search(
                    r"stable diffusion|midjourney|dall.e|comfyui|generative ai",
                    str(src.info.get("parameters", ""))
                    + str(src.info.get("Software", ""))
                    + str(src.getexif().get(305, "")),
                    re.I,
                )
            )
            pic = ImageOps.exif_transpose(src).convert("RGB")
            pic.thumbnail((1440, 1440))
            gray = pic.convert("L")
            edges = ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES)).stddev[0]
            low_detail = (
                min(pic.size) < 180 or edges < 10 or ImageStat.Stat(gray).stddev[0] < 8
            )
            file = io.BytesIO()
            pic.save(file, "JPEG", quality=89)
            body = file.getvalue()
    except Exception:
        raise HTTPException(
            422,
            "Upload one JPEG, PNG or WebP up to 3 MB and 16 MP, at least 32 pixels per side.",
        )
    digest = hashlib.sha256(body).hexdigest()
    if env("S3_ENDPOINT"):
        storage().put_object(
            Bucket="evidence", Key=digest, Body=body, ContentType="image/jpeg"
        )
    else:
        folder = DATA / "evidence"
        folder.mkdir(exist_ok=True)
        (folder / digest).write_bytes(body)
    return digest, dict(
        width=pic.width,
        height=pic.height,
        low_detail=low_detail,
        synthetic_metadata=provenance,
    )


def load_photo(key):
    if not re.fullmatch("[0-9a-f]{64}", key):
        raise FileNotFoundError
    if env("S3_ENDPOINT"):
        return storage().get_object(Bucket="evidence", Key=key)["Body"].read()
    return (DATA / "evidence" / key).read_bytes()


@lru_cache
def vision_models():
    from transformers import pipeline

    return (
        pipeline("zero-shot-image-classification", model=env("CLIP_PATH"), device=-1),
        pipeline("image-classification", model=env("DETECTOR_PATH"), device=-1),
    )


def inspect_image(f):
    info = dict(f["image"])
    flags = []
    if not f["photo"]:
        if f["reason"] in ("Damaged", "Wrong item", "Missing parts"):
            flags.append("Photo required for this reason")
        return dict(checks="No image", flags=flags)
    if f["reused"]:
        flags.append("Photo matches another return")
    if info["low_detail"]:
        flags.append("Low-detail evidence")
    if info["synthetic_metadata"]:
        flags.append("Generation software tag detected")
    info["checks"] = "Quality, exact duplicate and metadata"
    if env("CLIP_PATH") and env("DETECTOR_PATH"):
        clip, detector = vision_models()
        pic = Image.open(io.BytesIO(load_photo(f["photo"])))
        labels = [
            "headphones",
            "a shoe",
            "a wrist watch",
            "a backpack",
            "a sweatshirt",
            "a speaker",
            "sunglasses",
            "a camera",
            "a water bottle",
            "another object",
        ]
        top = clip(pic, candidate_labels=labels)[0]
        det = detector(pic, top_k=None)
        score = next(
            x["score"] for x in det if x["label"] == env("FAKE_LABEL", "artificial")
        )
        info.update(
            clip=top, synthetic_score=score, checks="CLIP + image classifier + metadata"
        )
        if top["label"] != labels[f["sku"]] or top["score"] < 0.45:
            flags.append("Product match uncertain")
        if score >= 0.7:
            flags.append("Image classifier requests inspection")
    else:
        flags.append("Photo requires visual inspection")
    return dict(**info, flags=flags)
