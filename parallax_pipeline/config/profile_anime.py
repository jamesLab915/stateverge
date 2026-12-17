"""Anime background style: clean flat-color cityscape, bright daylight."""

SD_MODEL = "anything-v5.safetensors"
CONTROLNET_MODEL = "control_v11p_sd15_lineart.pth"
DENOISE_STRENGTH = 0.75
CFG_SCALE = 8
STEPS = 25
SAMPLER = "euler_a"

# Post-stylize color grade.
COLOR_CORRECTION = True
SATURATION_BOOST = 1.3      # 清新不过度
CONTRAST_BOOST = 1.2

POSITIVE_PROMPT = """
anime background art, urban cityscape, clean flat color illustration,
bright blue sky, soft sunlight, empty street, detailed architecture,
makoto shinkai style, studio ghibli background, cel shading,
sharp outlines, vibrant colors, professional animation background,
vibrant colors, highly saturated, vivid, rich color palette,
colorful, bold colors
"""

NEGATIVE_PROMPT = """
photorealistic, people, faces, crowds, blurry, grain, noise,
dark, gloomy, watermark, text, logo, low quality, ugly
"""
