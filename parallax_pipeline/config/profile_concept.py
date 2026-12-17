"""Concept-art style: golden-hour sunset city, painterly and cinematic."""

SD_MODEL = "deliberate_v3.safetensors"
CONTROLNET_MODEL = "control_v11p_sd15_lineart.pth"
DENOISE_STRENGTH = 0.80
CFG_SCALE = 9
STEPS = 28
SAMPLER = "euler_a"

# Post-stylize color grade.
COLOR_CORRECTION = True
SATURATION_BOOST = 1.5      # 紫粉要爆
CONTRAST_BOOST = 1.2

POSITIVE_PROMPT = """
concept art cityscape, golden hour sunset, purple and pink atmosphere,
warm light on buildings, volumetric light rays, painterly style,
saturated colors, cinematic composition, urban canyon,
professional digital painting, ArtStation trending,
vibrant colors, highly saturated, vivid, rich color palette,
colorful, bold colors
"""

NEGATIVE_PROMPT = """
photorealistic, anime, cartoon, blurry, watermark, text,
low quality, dark, night, neon, oversaturated skin
"""
