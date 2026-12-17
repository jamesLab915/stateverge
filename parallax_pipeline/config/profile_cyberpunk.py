"""Cyberpunk style: neon night, rainy reflective streets, high contrast."""

SD_MODEL = "meinamix_meinaV11.safetensors"
CONTROLNET_MODEL = "control_v11p_sd15_lineart.pth"
DENOISE_STRENGTH = 0.85
CFG_SCALE = 10
STEPS = 30
SAMPLER = "dpm_2m_karras"

# Post-stylize color grade.
COLOR_CORRECTION = True
SATURATION_BOOST = 1.6      # 霓虹要炸
CONTRAST_BOOST = 1.2

POSITIVE_PROMPT = """
cyberpunk cityscape, neon lights, night scene, rainy street,
pink and cyan neon glow, dark atmosphere, futuristic buildings,
anime style, blade runner aesthetic, neon signs, reflections on wet road,
high contrast, dramatic lighting, professional digital art,
vibrant colors, highly saturated, vivid, rich color palette,
colorful, bold colors
"""

NEGATIVE_PROMPT = """
photorealistic, daylight, bright, white sky, blurry,
watermark, text, low quality, washed out, people faces
"""
