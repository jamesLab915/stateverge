#!/usr/bin/env python3
"""Generate AI image prompt packages for StateVerge Light EN Christmas albums.

Reads the 8 christmas_* entries from albums_en.json and writes 20 scene prompts
per category under data/seasonal/christmas_light_en/prompts/<category>/.

Idempotent: re-running overwrites existing prompt files.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
CATALOG = REPO / "data/music_library/en_v2/albums_en.json"
OUT_ROOT = REPO / "data/seasonal/christmas_light_en/prompts"
MANIFEST = OUT_ROOT / "prompt_manifest.json"
PROMPTS_PER_CATEGORY = 20
VERSION = "christmas_light_en_v1"

TARGET_CATEGORIES = [
    "christmas_orchestral",
    "christmas_gospel_pop",
    "christmas_piano_ambient",
    "christmas_rnb_soul",
    "christmas_worship_contemporary",
    "christmas_hymn_reimagined",
    "christmas_sleep_ambient",
    "christmas_lofi_city",
]

GLOBAL_NEGATIVE = (
    "text, watermark, logo, distorted hands, ugly faces, low resolution, "
    "extra limbs, blurry, oversaturated, cartoon, anime, 3d render, "
    "deformed anatomy, duplicate people, cropped faces, harsh flash"
)

GLOBAL_STYLE = (
    "16:9 cinematic, emotional, YouTube music video quality, family friendly, "
    "Christmas atmosphere, soft light, professional composition, no text, "
    "no watermark, no logo, photorealistic, film still, shallow depth of field"
)


def _scene(
    subject: str,
    environment: str,
    lighting: str,
    camera: str,
    color_palette: str,
    mood: str,
) -> dict[str, str]:
    return {
        "subject": subject,
        "environment": environment,
        "lighting": lighting,
        "camera": camera,
        "color_palette": color_palette,
        "mood": mood,
    }


# 20 scene templates per category — subject/environment vary; mood/style anchored.
CATEGORY_SCENES: dict[str, dict[str, Any]] = {
    "christmas_orchestral": {
        "visual_style": (
            "Grand cinematic Christmas in Manhattan, Rockefeller-style lights, "
            "snowy city streets, elegant orchestra feeling, golden lights, epic but warm"
        ),
        "default_mood": "majestic, nostalgic, warm, hopeful",
        "scenes": [
            _scene(
                "Empty Fifth Avenue at dawn after snowfall, distant silhouettes of pedestrians",
                "Manhattan canyon of art-deco towers, Rockefeller-style tree lights glowing in the distance",
                "Soft golden hour light mixing with warm streetlamp glow, gentle snowfall",
                "Wide establishing shot, 24mm lens, slow dolly forward, eye level",
                "Gold, amber, deep blue shadows, warm white Christmas lights",
                "majestic, quiet anticipation",
            ),
            _scene(
                "Grand Christmas tree reflected in wet pavement puddles",
                "Rockefeller Center plaza at night, ice rink barely visible, towering illuminated tree",
                "Thousands of warm white bulbs creating soft bokeh, ambient city glow",
                "Low angle looking up at tree, 35mm, static tripod shot",
                "Warm gold, emerald accents, midnight blue sky",
                "epic, celebratory, cinematic",
            ),
            _scene(
                "Horse-drawn carriage passing through snowy Central Park South",
                "Tree-lined park path, city skyline peeking through bare branches",
                "Lantern-style park lamps casting pools of amber light on fresh snow",
                "Tracking shot alongside carriage, 50mm, shallow depth of field",
                "Amber, cream, forest green, soft gray snow",
                "romantic, timeless, elegant",
            ),
            _scene(
                "Brooklyn Bridge cables framing a distant Manhattan skyline at Christmas",
                "Snow-dusted bridge walkway, East River below, city lights across the water",
                "Blue hour twilight with warm window lights dotting the skyline",
                "Wide panoramic from bridge walkway, 24mm, slow pan right",
                "Steel blue, gold window lights, white snow highlights",
                "grand, reflective, cinematic",
            ),
            _scene(
                "Concert hall exterior with patrons in winter coats arriving",
                "Lincoln Center plaza, illuminated fountain, holiday wreaths on columns",
                "Warm interior light spilling through glass doors onto snowy steps",
                "Medium wide shot from plaza, 35mm, slight crane up",
                "Ivory stone, gold wreaths, burgundy accents",
                "refined, anticipatory, cultured",
            ),
            _scene(
                "Snow falling over the Hudson River with ferry lights crossing",
                "West Side waterfront, distant Jersey City lights, gentle river mist",
                "Cool moonlight mixed with warm ferry window glow",
                "Slow push-in from waterfront railing, 85mm telephoto compression",
                "Deep navy, silver moonlight, warm amber ferry lights",
                "serene, expansive, orchestral",
            ),
            _scene(
                "Elegant department store window display with vintage Christmas scene",
                "Fifth Avenue storefront, passersby reflected in glass, light snow",
                "Soft display lighting with warm interior store glow behind",
                "Close-medium through window glass, 50mm, slight reflection layering",
                "Cream, gold, deep red, soft white snow",
                "nostalgic, charming, storybook",
            ),
            _scene(
                "Grand hotel lobby with towering Christmas tree and marble floors",
                "Plaza Hotel-style interior, sweeping staircase, garland-draped banisters",
                "Crystal chandelier light mixing with tree lights, warm and diffused",
                "Wide interior establishing, 24mm, slow tilt up from floor to tree top",
                "Gold, cream marble, evergreen, warm white lights",
                "luxurious, welcoming, festive",
            ),
            _scene(
                "Radio City Music Hall marquee glowing on a snowy evening",
                "Sixth Avenue street scene, taxis passing, holiday crowds in coats",
                "Neon marquee warmth against cool blue street atmosphere",
                "Street-level medium wide, 35mm, slight Dutch angle for energy",
                "Art-deco gold, red marquee glow, cool blue street",
                "vibrant, iconic, celebratory",
            ),
            _scene(
                "Snow-covered Bethesda Terrace in Central Park at twilight",
                "Stone archway, angel fountain partially frozen, bare winter trees",
                "Last blue light of day with warm path lamps beginning to glow",
                "Through-arch framing shot, 35mm, centered symmetry",
                "Stone gray, soft blue twilight, warm lamp amber",
                "peaceful, sacred, natural grandeur",
            ),
            _scene(
                "Yellow taxi crossing a snowy intersection with holiday traffic lights",
                "Midtown crossroads, steam rising from subway grates, blurred pedestrians",
                "Wet street reflections doubling city lights, soft snowfall backlit",
                "Low street-level tracking, 24mm wide, motion blur on taxi",
                "Yellow taxi, red-green traffic bokeh, gold reflections",
                "dynamic, urban, alive",
            ),
            _scene(
                "St. Patrick's Cathedral facade lit for Christmas beside Rockefeller tree",
                "Fifth Avenue church steps, worshippers entering, snow on stone",
                "Floodlit Gothic stone warm against cool night sky",
                "Wide symmetrical front elevation, 35mm, static",
                "Warm stone gold, Gothic shadows, Christmas white lights",
                "reverent, grand, spiritual",
            ),
            _scene(
                "Ice skaters on Wollman Rink with Central Park skyline behind",
                "Rink surrounded by snow-dusted trees, city towers beyond treeline",
                "Rink floodlights creating soft glow on ice, twilight sky",
                "Elevated wide shot from park hillside, 50mm",
                "Ice blue-white, warm rink lights, dusky purple sky",
                "joyful, active, winter magic",
            ),
            _scene(
                "Grand Central Terminal concourse with holiday wreath on clock",
                "Beaux-Arts interior, constellation ceiling, commuters in winter coats",
                "Warm golden interior light, sunbeams through tall windows",
                "Wide interior from balcony level, 24mm, slow pan",
                "Gold leaf, teal ceiling, warm amber light",
                "bustling, timeless, warm",
            ),
            _scene(
                "Snowy rooftop view of Empire State Building with red-green holiday lights",
                "Urban rooftop garden with string lights, steam vents, distant towers",
                "Building spire lit in Christmas colors against deep night sky",
                "Telephoto rooftop POV, 85mm, shallow DOF on foreground lights",
                "Red-green spire, warm rooftop string lights, navy sky",
                "iconic, elevated, breathtaking",
            ),
            _scene(
                "Violin case on a park bench with snow falling around it",
                "Central Park bench near a lamp post, bare trees, distant city glow",
                "Single warm lamp post creating circle of light in falling snow",
                "Medium close on bench, 50mm, soft focus background",
                "Warm amber lamp, white snow, muted green bench",
                "poetic, melancholic, musical",
            ),
            _scene(
                "Christmas market stalls on Bryant Park with steam from food vendors",
                "Holiday shops, ice rink in background, skyscrapers surrounding park",
                "Warm vendor lights, steam backlit, cool evening ambient",
                "Handheld street documentary style, 35mm, gentle movement",
                "Warm vendor amber, cool blue dusk, red holiday accents",
                "cozy, communal, festive",
            ),
            _scene(
                "Snow globe perspective of Manhattan skyline miniature scene",
                "Stylized snow globe interior with tiny buildings and falling glitter-snow",
                "Soft internal glow, dreamy diffused light through glass",
                "Macro close-up of snow globe, 100mm, extreme shallow DOF",
                "Warm gold interior, cool blue glass reflections",
                "whimsical, nostalgic, magical",
            ),
            _scene(
                "Empty orchestra stage with single spotlight on music stand with carol sheet",
                "Carnegie Hall-style concert stage, velvet curtains, empty seats",
                "Single warm spotlight on stand, rest of hall in soft shadow",
                "From audience center, 50mm, slow push toward stage",
                "Deep red velvet, warm spotlight gold, dark wood stage",
                "anticipatory, intimate, musical",
            ),
            _scene(
                "Aerial view of Manhattan grid at Christmas night, lights forming patterns",
                "Bird's eye city grid, avenues glowing with holiday decorations",
                "City lights creating warm grid pattern against dark East River",
                "High aerial drone shot, wide angle, slow descent",
                "Warm gold grid, dark river blue, white avenue snow",
                "epic, vast, awe-inspiring",
            ),
        ],
    },
    "christmas_gospel_pop": {
        "visual_style": (
            "Warm church, candlelight, joyful family gathering, gospel choir atmosphere, "
            "healing grace, emotional faces but avoid close-up distorted faces"
        ),
        "default_mood": "joyful, communal, spirit-filled, healing",
        "scenes": [
            _scene("Multi-generational family entering a warmly lit church on Christmas Eve", "Red-brick neighborhood church with wreath on doors, light snow on steps", "Warm interior light spilling through open doors, candle glow inside", "Wide shot from church steps looking in, 35mm", "Warm amber, brick red, evergreen, soft white", "welcoming, communal"),
            _scene("Gospel choir in robes on church risers, mouths open in song, seen from mid-distance", "Church sanctuary with stained glass windows, pews filled with congregation", "Warm stage lighting from above, candlelight along aisles", "Medium wide from back of sanctuary, 35mm, no extreme close-ups", "Purple robes, gold light, warm wood tones", "uplifting, powerful"),
            _scene("Hands clapping in rhythm, diverse congregation visible in soft focus background", "Church interior during worship, hymnals on laps, Christmas garland on pews", "Warm overhead lights with candle accents on window sills", "Medium shot of hands, 50mm, faces softly blurred in background", "Warm skin tones, gold light, deep red pew cushions", "energetic, joyful"),
            _scene("Hammond organ pipes and pianist on stage, seen from congregation perspective", "Church altar area decorated with poinsettias and white candles", "Warm spotlight on musicians, soft ambient fill from candles", "From pew level looking forward, 50mm", "Gold organ pipes, white candles, green poinsettias", "soulful, reverent"),
            _scene("Children in Christmas pageant costumes on small church stage", "Community church basement converted to stage, parents watching from chairs", "Warm stage lights, homemade decorations, string lights overhead", "Wide shot capturing stage and audience, 35mm", "Red-green costumes, warm yellow lights, wood panel walls", "innocent, heartwarming"),
            _scene("Family holding candles during silent night moment, faces lit from below", "Darkened church sanctuary, single Christmas tree lit at front", "Candlelight only, warm flickering glow on faces at respectful distance", "Medium group shot, 50mm, faces visible but not extreme close-up", "Warm candle gold, deep shadow blue, soft skin tones", "peaceful, sacred, tender"),
            _scene("Church kitchen with volunteers serving Christmas dinner to community", "Basement fellowship hall, long tables with food, steam rising from dishes", "Fluorescent mixed with warm string lights, steam backlit", "Documentary wide, 35mm, natural movement", "Warm food tones, checkered tablecloths, festive red accents", "generous, communal, warm"),
            _scene("Elderly woman and young girl lighting Advent candles together at altar", "Church altar with Advent wreath, four candles, one newly lit", "Soft warm light from candles, stained glass filtering daylight", "Medium two-shot from side angle, 50mm", "Purple Advent, gold candlelight, stained glass colors", "gentle, passing tradition, grace"),
            _scene("Choir rehearsal in empty church, director gesturing, afternoon light through windows", "Empty sanctuary, music stands arranged, coats on pew backs", "Natural afternoon light through stained glass creating color patches", "Wide from balcony, 35mm, static", "Stained glass rainbow, warm wood, soft gray afternoon", "preparatory, focused, authentic"),
            _scene("Congregation raising hands in worship, seen from behind at respectful distance", "Church interior, large cross on wall, Christmas banner above altar", "Warm golden light from stage, silhouettes of raised hands", "From back pew, wide 24mm, backs to camera", "Silhouette black, warm gold stage light, deep red banner", "transcendent, unified, powerful"),
            _scene("Church exterior with bell tower, snow falling, warm windows glowing", "Small-town church on a quiet street, picket fence, bare trees", "Interior warmth visible through frosted windows, bell tower against gray sky", "Wide establishing, 35mm, slight low angle", "Warm window gold, white snow, gray-blue sky", "peaceful, inviting, timeless"),
            _scene("Gospel singer at microphone on church stage, eyes closed, mid-performance", "Church stage with simple backdrop, musicians behind, Christmas wreath on mic stand", "Warm spotlight from above, soft blue fill from stage monitors", "Medium shot from audience, 85mm, face at natural distance", "Warm spotlight, deep blue shadow, gold microphone", "passionate, anointed, soulful"),
            _scene("Family walking home from church service, breath visible in cold air, laughing", "Residential street with Christmas lights on houses, church steeple behind", "Street lamps and house Christmas lights, cool blue evening air", "Tracking shot from across street, 50mm", "Cool blue air, warm house lights, colorful decorations", "joyful, fulfilled, homeward"),
            _scene("Church nursery with babies in Christmas outfits, caregiver smiling", "Bright nursery room, crib with mobile, small Christmas tree in corner", "Soft warm nursery lighting, natural window light", "Medium wide, 35mm, gentle and family-friendly", "Soft pastels, warm cream, gentle green", "tender, nurturing, innocent"),
            _scene("Usher handing out programs at church entrance, greeting families warmly", "Church narthex with coat rack, welcome banner, poinsettia display", "Warm foyer lighting, daylight from open doors", "Medium shot at entrance, 35mm", "Warm wood, red poinsettias, cream walls", "hospitable, warm, welcoming"),
            _scene("Church basement food pantry with volunteers packing Christmas gift boxes", "Storage room with shelves of canned goods, wrapped presents stacked", "Practical overhead lighting with warm accent from window", "Wide documentary, 35mm", "Cardboard brown, red-green wrapping, warm skin tones", "generous, practical, loving"),
            _scene("Baptismal font decorated with Christmas greenery and white candles", "Church side chapel, small altar, quiet and intimate space", "Soft candlelight, single window with snow visible outside", "Medium interior, 50mm, centered on font", "White candles, green garland, soft stone gray", "sacred, quiet, renewing"),
            _scene("Choir members hugging after Christmas service, genuine smiles, coats on", "Church parking lot, cars with frost, breath in cold air", "Overcast daylight with warm breath vapor, car headlights", "Medium group, 35mm, natural candid feel", "Winter coat colors, warm breath white, gray sky", "connected, grateful, blessed"),
            _scene("Church steeple with cross against dramatic sunset sky on Christmas Eve", "Silhouette of steeple and bare trees, distant neighborhood lights", "Golden sunset backlighting steeple, warm gradient sky", "Telephoto silhouette, 85mm, static", "Gold-orange sunset, black silhouette, warm horizon", "hopeful, majestic, eternal"),
            _scene("Open hymnal on pew with Christmas carol page, candle beside it", "Church pew detail, velvet cushion, garland on pew end", "Single candle warm glow on hymnal pages, soft ambient", "Close detail shot, 50mm, shallow DOF", "Cream pages, gold candlelight, deep red cushion", "quiet, devotional, intimate"),
        ],
    },
    "christmas_piano_ambient": {
        "visual_style": (
            "Quiet snowy window, piano room, fireplace, soft winter night, "
            "peaceful Christmas, instrumental mood"
        ),
        "default_mood": "contemplative, intimate, peaceful, still",
        "scenes": [
            _scene("Grand piano in dimly lit room, lid open, sheet music for Silent Night", "Elegant living room with tall windows showing falling snow outside", "Single warm lamp on piano, snow-light blue from windows", "Wide room shot, 35mm, piano as focal point", "Warm amber lamp, cool blue window, black piano gloss", "contemplative, solitary"),
            _scene("Snow falling outside frost-edged window, candle on sill, no people", "Window seat with cushion, sheer curtain, bare tree branch outside", "Candle warm glow inside, cool blue snow light outside", "Close on window, 50mm, interior warm vs exterior cool", "Warm candle gold, cool blue-white snow", "still, meditative"),
            _scene("Fireplace with gentle flames, stocking hung, no people visible", "Cozy living room corner, armchair nearby, small Christmas tree", "Fire as primary light source, soft warm flicker", "Medium interior, 35mm, fire in lower frame", "Orange fire glow, deep red stocking, warm brown wood", "cozy, restful"),
            _scene("Upright piano in small apartment, snow visible through fire escape window", "Modest NYC apartment, radiator, simple decorations, single strand of lights", "Soft lamp light, cool window light mixing gently", "Medium wide, 35mm, lived-in authenticity", "Warm lamp, cool window blue, muted apartment tones", "intimate, humble, real"),
            _scene("Piano bench with open book, cup of tea steaming beside it", "Reading nook by window, blanket draped on bench, snow outside", "Warm reading lamp, steam backlit, soft snow glow", "Close detail, 50mm, shallow DOF on steam", "Warm tea amber, cream pages, soft gray blanket", "quiet, personal, warm"),
            _scene("Empty conservatory with piano, glass ceiling showing snowfall", "Victorian glass conservatory, potted plants, dusting of snow on glass", "Diffused daylight through snowy glass ceiling, soft and even", "Wide interior looking up, 24mm", "Green plants, white snow on glass, warm wood floor", "serene, botanical, light"),
            _scene("Snow-covered garden seen through French doors, piano silhouette inside", "Music room with French doors, sheer curtains, garden with snow-laden trees", "Interior silhouette against bright snowy exterior", "From inside looking out, 35mm, piano edge in frame", "Dark interior silhouette, bright white garden", "contrasted, peaceful, private"),
            _scene("Single candle on piano lid reflecting in glossy black surface", "Dark room, only candle and faint window snow-light visible", "Candle as sole warm light, reflection doubling glow", "Close on piano lid, 85mm, extreme shallow DOF", "Gold candle, black piano reflection, deep shadow", "minimal, sacred, focused"),
            _scene("Music room at midnight, clock showing twelve, snow falling outside", "Traditional study with bookshelf, clock on mantel, small tree", "Clock face softly lit, window snow backlit by moon", "Wide room, 35mm, clock and window both visible", "Deep midnight blue, warm clock glow, white snow", "timeless, hushed, magical"),
            _scene("Piano keys close-up, fingers not visible, dust motes in light beam", "Piano keyboard detail, metronome on top, Christmas card propped", "Single light beam through window catching dust motes", "Macro on keys, 100mm, shallow DOF", "Ivory keys, gold dust motes, warm wood", "detailed, quiet, musical"),
            _scene("Lake house living room with piano facing frozen lake window", "Rustic lake house, stone fireplace, floor-to-ceiling windows, frozen lake", "Fire and fading dusk light, cool blue lake reflection", "Wide from behind piano toward window, 24mm", "Warm fire orange, cool lake blue, natural wood", "remote, peaceful, expansive"),
            _scene("Chapel with small piano, stained glass casting colored light on keys", "Small stone chapel, wooden piano, single pew, wreath on door", "Stained glass colored patches on piano and floor", "Medium interior, 35mm, colored light as feature", "Stained glass jewel tones, warm stone, dark wood", "sacred, colored, still"),
            _scene("Bedroom with digital piano, fairy lights on headboard, snow on window", "Simple bedroom, fairy lights, mug on nightstand, soft blanket", "Fairy light warm glow, cool window snow-light", "Medium bedroom, 35mm, cozy personal space", "Warm fairy gold, soft white bedding, cool blue window", "personal, gentle, restful"),
            _scene("Library with piano between bookshelves, ladder, reading lamp", "Grand home library, leather chairs, books floor to ceiling", "Reading lamp pools of warm light, snow visible through dome window", "Wide library, 24mm, piano centered between shelves", "Leather brown, gold lamp, green book spines", "scholarly, warm, cultured"),
            _scene("Piano on stage of empty small concert hall, single ghost light", "Intimate recital hall, red velvet seats, Christmas garland on balcony", "Single ghost light on piano, rest in soft shadow", "From back row, 50mm, slow push toward piano", "Red velvet, warm ghost light, dark hall", "anticipatory, elegant, hushed"),
            _scene("Snow globe on piano with miniature piano inside, meta and whimsical", "Piano top surface, sheet music, snow globe as decoration", "Soft ambient room light, snow globe internal glow", "Close on snow globe, 85mm, piano blurred behind", "Warm gold globe, black piano, soft bokeh", "whimsical, layered, gentle"),
            _scene("Winter garden room with piano, icicles on exterior glass, plants inside", "Sunroom with tropical plants thriving despite snow outside", "Diffused daylight, icicles catching light on exterior", "Wide sunroom, 35mm, contrast of green inside white outside", "Green plants, white icicles, warm wood floor", "contrasted, alive, sheltered"),
            _scene("Attic room with upright piano, slanted ceiling, snow on skylight", "Cozy attic conversion, exposed beams, rug, small window with snow", "Warm desk lamp, cool skylight snow-light from above", "Medium attic, 35mm, intimate angled space", "Warm wood beams, cool skylight blue, cream rug", "hidden, cozy, private"),
            _scene("Piano reflected in polished hardwood floor, Christmas tree lights bokeh", "Open plan living room, tree in background, floor reflecting everything", "Tree lights creating bokeh, soft ambient room glow", "Low angle near floor, 24mm, reflection as mirror", "Warm tree bokeh, polished floor amber, soft focus", "dreamy, reflective, warm"),
            _scene("Dawn light beginning through snowy window, piano waiting in silence", "Same room as night scenes but now soft pink dawn light entering", "Cool dawn pink mixing with remaining warm candle stub", "Wide room, 35mm, dawn light as new element", "Pink dawn, warm candle remnant, soft gray room", "renewal, hope, new day"),
        ],
    },
    "christmas_rnb_soul": {
        "visual_style": (
            "Cozy NYC apartment, city night lights, warm soul Christmas, "
            "street lamps, brownstone, intimate holiday mood"
        ),
        "default_mood": "smooth, warm, intimate, confident",
        "scenes": [
            _scene("Couple silhouetted against apartment window, city Christmas lights beyond", "High-rise apartment, floor-to-ceiling windows, minimal furniture, string lights inside", "Interior string lights warm, city bokeh cool through window", "Medium silhouette, 50mm, faces not detailed", "Warm interior gold, cool city blue-red bokeh", "romantic, urban, intimate"),
            _scene("Brownstone stoop with wreath, warm light from parlor window, light snow", "Brooklyn brownstone row, iron railing, steps swept clean", "Warm parlor glow through bay window, cool street lamp", "Street level medium wide, 35mm", "Brownstone brown, warm window gold, white snow", "neighborhood, authentic, warm"),
            _scene("Rhodes electric piano in apartment corner, vinyl records on shelf, city view", "Loft apartment, exposed brick, Christmas cactus on windowsill", "Warm desk lamp on piano, city lights through industrial windows", "Medium interior, 35mm, lived-in soul aesthetic", "Brick red, warm lamp amber, cool window blue", "soulful, creative, urban"),
            _scene("Fire escape view of Christmas-lit alley, steam rising, distant music implied", "NYC alley between buildings, fire escapes, string lights crossing alley", "String lights warm, steam backlit from vent, cool night air", "From fire escape looking down, 35mm", "Warm string lights, cool blue alley, white steam", "atmospheric, urban, moody"),
            _scene("Kitchen with soul food Christmas dinner cooking, steam, warm light", "Apartment kitchen, pots on stove, cornbread, collard greens, tree in corner", "Stove and oven glow, warm overhead kitchen light", "Medium kitchen, 35mm, steam and warmth", "Warm food tones, gold kitchen light, green tree", "homey, generous, loving"),
            _scene("Record player spinning vinyl, Christmas album cover visible, candle nearby", "Apartment living room detail, shelf of records, cozy rug", "Warm candle and lamp, turntable in motion blur", "Close detail, 50mm, shallow DOF", "Warm vinyl black, gold candle, cream album cover", "nostalgic, tactile, warm"),
            _scene("Taxi interior at night, passenger watching Christmas lights pass", "Yellow cab back seat, rain on window, city lights streaking", "Dashboard glow, passing streetlight streaks through wet glass", "From front seat looking back, 35mm, passenger in soft focus", "Yellow cab, red-green light streaks, wet glass", "transient, reflective, urban"),
            _scene("Rooftop gathering, string lights, city skyline, people at distance", "Brooklyn rooftop, heat lamp, folding chairs, Manhattan skyline", "String lights warm, city skyline cool, heat lamp orange glow", "Wide rooftop, 24mm, people as small figures", "Warm string lights, cool skyline, orange heat lamp", "social, elevated, festive"),
            _scene("Jazz bar exterior on Christmas night, neon sign, snow on awning", "Greenwich Village jazz club, neon OPEN sign, saxophone decal", "Neon warm against cool night, snow on red awning", "Street level, 35mm, slight rain or snow", "Neon red-green, dark blue night, white snow", "sophisticated, nocturnal, cool"),
            _scene("Apartment hallway with neighbor doors decorated, wreath, packages", "Classic NYC apartment hallway, numbered doors, linoleum floor", "Warm light from under doors, single hallway bulb", "Down hallway perspective, 35mm, depth", "Warm door glow, muted hallway green, red wreaths", "community, urban, familiar"),
            _scene("Bedroom with city night view, Christmas lights on nightstand, two mugs", "Bedroom, unmade bed, city glow through blinds, soft lamp", "City glow through blinds, warm bedside lamp", "Medium bedroom, 50mm, intimate but not explicit", "Warm lamp, cool city stripes through blinds", "intimate, quiet, loving"),
            _scene("Snow falling on Harlem street with brownstones, warm church windows", "Harlem residential street, historic brownstones, church at end of block", "Church windows warm gold, street lamps amber, cool snow", "Wide street, 35mm, church as focal point", "Warm gold church, brownstone brown, white snow", "community, heritage, warm"),
            _scene("Subway entrance with Christmas wreath, commuters descending, city energy", "Subway station entrance, wreath on railing, stairs descending", "Fluorescent mixed with warm street-level Christmas lights", "From street looking down stairs, 35mm", "Fluorescent white, warm street gold, red wreath", "urban, energetic, everyday"),
            _scene("Apartment balcony with railing lights, overlooking Christmas-lit street", "Third-floor balcony, railing wrapped in lights, street below decorated", "Railing lights warm, street decorations below, cool night sky", "From balcony looking down, 35mm", "Warm railing gold, colorful street below", "elevated, observing, peaceful"),
            _scene("Soul food restaurant window with Christmas decorations, steam on glass", "Corner restaurant, neon OPEN, Christmas tree visible inside", "Interior warm through steamy window, neon accent", "Through window from street, 50mm, steam on glass", "Warm interior gold, neon red, steam white", "inviting, community, warm"),
            _scene("Gift wrapping on apartment floor, ribbon, paper, tree in background", "Living room floor, wrapping supplies scattered, cozy scene", "Tree lights bokeh in background, warm floor lamp", "Overhead looking down, 35mm, flat lay aesthetic", "Red-green wrapping, warm bokeh, cream carpet", "preparatory, domestic, joyful"),
            _scene("Late night diner booth, coffee cups, Christmas lights in window", "Classic NYC diner, vinyl booth, Formica table, snow outside window", "Fluorescent diner light, Christmas lights in window warm accent", "Medium booth, 35mm, two place settings", "Fluorescent white, warm window bokeh, red vinyl", "late-night, contemplative, urban"),
            _scene("Snowy park bench with two coats draped, Central Park at night", "Central Park path, lamp post, snow-covered bench, city glow beyond trees", "Single lamp post warm pool of light on bench", "Medium bench, 50mm, coats implying presence without people", "Warm lamp pool, cool park blue, white snow", "romantic, implied, quiet"),
            _scene("Apartment door with Christmas wreath, welcome mat, warm light from crack", "Apartment entry, shoes by door, coat on hook visible inside", "Warm interior light through slightly open door, cool hallway", "Medium at door, 35mm, invitation to enter", "Warm interior gold, cool hallway, red wreath", "welcoming, home, arrival"),
            _scene("City rooftop water tower with Christmas star mounted, skyline behind", "Classic NYC rooftop, wooden water tower, star decoration, skyline", "Star lit warm, city skyline twinkling behind", "Low angle from rooftop, 35mm, star against sky", "Warm star gold, cool skyline blue, dark rooftop", "iconic, elevated, hopeful"),
        ],
    },
    "christmas_worship_contemporary": {
        "visual_style": (
            "Modern worship Christmas, candles, soft church light, peaceful prayer atmosphere, "
            "hope, grace, Emmanuel theme"
        ),
        "default_mood": "celebratory faith, hope, grace, Emmanuel",
        "scenes": [
            _scene("Modern worship stage with Christmas banner reading Emmanuel theme, empty before service", "Contemporary church auditorium, LED wall, drum kit, simple manger scene on stage", "Soft pre-service house lights, stage wash in warm white", "Wide from back of auditorium, 24mm", "Warm white stage, dark seats, gold banner accent", "anticipatory, sacred, modern"),
            _scene("Congregation with raised hands during worship, Christmas tree on stage", "Large modern sanctuary, tiered seating, atmospheric haze", "Stage backlight warm gold, congregation silhouettes", "Wide from side, 35mm, backs and silhouettes", "Gold backlight, dark silhouettes, green tree", "transcendent, unified, worshipful"),
            _scene("Acoustic guitar and piano on worship stage, candles lining stage edge", "Minimal worship stage, wooden cross center, poinsettias", "Warm candle line along stage front, soft spot on instruments", "Medium stage, 50mm, instruments as focus", "Warm candle gold, natural wood, white poinsettias", "intimate, musical, reverent"),
            _scene("Prayer room with candles, journals, soft worship music implied", "Small side room, cushions on floor, candles on low table, cross on wall", "Candle-only lighting, warm and flickering", "Medium interior, 35mm, no people", "Warm candle gold, cream walls, dark wood cross", "contemplative, personal, prayerful"),
            _scene("Nativity scene on modern church stage, simple and elegant", "Stage with wooden manger, star projection on back wall, hay bale", "Star projection cool blue-white, warm spot on manger", "Medium stage, 50mm, centered on manger", "Cool star blue, warm manger gold, simple wood", "Emmanuel, incarnation, humble"),
            _scene("Baptism tank decorated with Christmas greenery for winter baptism", "Modern church baptism area, clear tank, greenery garland, candles", "Underwater lights soft blue, candle warm accent", "Wide baptism area, 35mm", "Soft blue water, green garland, warm candles", "renewing, sacred, celebratory"),
            _scene("Youth group Christmas service, teenagers with glow sticks during worship", "Modern church youth room, LED lights, simple stage, energetic atmosphere", "Colorful LED wash, warm and cool mixing", "Wide youth room, 24mm, energy and movement", "Purple-blue LED, warm skin tones, colorful", "energetic, young, faithful"),
            _scene("Communion table with bread and cup, Christmas candles, white cloth", "Church altar area, simple communion setup, Advent wreath nearby", "Candlelight on communion elements, soft ambient", "Close on table, 50mm, shallow DOF", "White cloth, gold candlelight, deep red wine", "sacred, remembering, Emmanuel"),
            _scene("Church foyer with welcome desk, Emmanuel banner, hot cocoa station", "Modern church lobby, coffee bar, Christmas decorations, families arriving", "Bright foyer lighting, warm and inviting", "Wide foyer, 35mm, community gathering", "Warm lobby light, red-green accents, cream walls", "welcoming, community, festive"),
            _scene("Outdoor church Christmas Eve service, tent with heaters, stars above", "Church parking lot tent, string lights, portable stage, breath in cold air", "String lights warm, starry cold sky, heater orange glow", "Wide outdoor, 35mm, tent and sky", "Warm string lights, cold blue sky, white breath", "communal, bold, faithful"),
            _scene("Worship leader at piano, eyes closed, Christmas lights on piano", "Stage close-up at respectful distance, microphone, in-ear monitor", "Soft warm spotlight, Christmas lights on piano as accent", "Medium from audience, 85mm, natural performance distance", "Warm spotlight, green-red piano lights", "leading, anointed, present"),
            _scene("Children placing figures in church nativity scene, supervised by adults", "Church foyer nativity display, child-height, hay on floor", "Natural foyer light, warm and gentle", "Medium group at distance, 35mm, candid documentary", "Warm skin tones, hay gold, colorful costumes", "innocent, participatory, Emmanuel"),
            _scene("Empty church after Christmas service, candles still burning, hymnals open", "Sanctuary after service, programs on pews, candles on windowsills", "Remaining candle glow, dim house lights", "Wide sanctuary, 35mm, quiet aftermath", "Warm candle remnants, dark seats, soft ambient", "peaceful, lingering, sacred"),
            _scene("Church band rehearsal, Christmas carol arrangement, casual and authentic", "Church green room or side stage, instruments, music stands, coffee cups", "Practical rehearsal lighting, warm and honest", "Wide rehearsal, 35mm, documentary feel", "Warm practical light, black instruments, casual clothes", "preparatory, authentic, musical"),
            _scene("Star of Bethlehem projected on church ceiling during candlelight service", "Darkened sanctuary, congregation holding candles, star on ceiling", "Candlelight below, star projection cool white above", "Wide looking up, 24mm, star and candles both visible", "Cool star white, warm candle gold below", "Emmanuel, cosmic, humble"),
            _scene("Church prayer garden in snow, bench, cross, single lit lantern", "Outdoor church garden, snow-covered bench, wooden cross, stone path", "Single lantern warm glow, blue twilight snow", "Medium garden, 35mm, peaceful solitude", "Warm lantern, white snow, dark wood cross", "contemplative, outdoor, sacred"),
            _scene("Worship team huddle praying before service, hands joined in circle", "Backstage area, equipment cases, Christmas wreath on wall", "Practical backstage light, intimate circle", "Overhead looking down at hands, 35mm", "Warm skin tones, dark floor, green wreath", "unified, preparatory, faithful"),
            _scene("Church livestream setup capturing Christmas service, cameras and lights", "Modern church with broadcast setup, multiple cameras, Christmas stage", "Professional broadcast lighting, warm stage wash", "Wide showing cameras and stage, 35mm", "Warm stage, cool monitor glow, professional", "modern, reaching, Emmanuel to all"),
            _scene("Sunrise through church east window on Christmas morning, empty pew", "Traditional church with east-facing window, dust motes in light beam", "Golden sunrise beam through window onto empty pew", "Wide interior, 35mm, light beam as subject", "Golden sunrise, dark wood pew, dust motes", "resurrection hope, new morning, grace"),
            _scene("Church steeple with Emmanuel banner, snow falling, community arriving", "Church exterior, parking lot filling, families with gifts, light snow", "Overcast daylight, warm interior visible through doors", "Wide exterior, 35mm, community gathering", "Gray sky, warm door glow, colorful coats", "communal, arriving, Emmanuel"),
        ],
    },
    "christmas_hymn_reimagined": {
        "visual_style": (
            "Classic old church, stained glass, ancient carols, timeless Christmas, "
            "warm candlelight, sacred but cinematic"
        ),
        "default_mood": "reverent, heritage, timeless, sacred",
        "scenes": [
            _scene("Ancient stone church exterior, ivy on walls, snow on graveyard headstones", "English countryside church, yew trees, iron gate, stone path", "Overcast soft daylight, warm glow from church windows", "Wide establishing, 35mm, church as timeless anchor", "Gray stone, green ivy, white snow, warm window gold", "timeless, rooted, sacred"),
            _scene("Stained glass window depicting nativity, light streaming through", "Gothic church interior, stone columns, wooden pews, dust motes in light", "Colored stained glass light patches on stone floor", "Low angle looking up at window, 24mm", "Jewel-tone stained glass, gray stone, gold dust motes", "reverent, artistic, ancient"),
            _scene("Cello leaning against church pew, bow on seat, sheet music for carol", "Empty church interior, candle on pew end, garland on column", "Single candle warm glow, stained glass ambient color", "Medium detail, 50mm, instrument as subject", "Warm wood cello, gold candle, colored glass light", "musical, reverent, intimate"),
            _scene("Church bell tower interior, ropes, bells, snow visible through slats", "Bell tower wooden structure, rope coils, pigeon feather, cold air", "Slatted window light, cold blue air, warm rope wood", "Medium interior, 35mm, vertical composition", "Dark wood, cold blue slats, warm rope tan", "ancient, ringing, calling"),
            _scene("Monks or choir in simple robes walking church cloister, snow in courtyard", "Stone cloister arcade, courtyard with snow, bare tree center", "Soft overcast daylight, stone reflecting cool light", "Wide cloister, 35mm, procession at distance", "Gray stone, black robes, white courtyard snow", "monastic, timeless, procession"),
            _scene("Ancient hymn book open on lectern, candle, quill pen beside it", "Church pulpit detail, velvet cloth, brass lectern eagle", "Candle warm on pages, soft ambient church light", "Close on lectern, 50mm, shallow DOF on pages", "Cream pages, gold candle, dark velvet", "scholarly, ancient, preserved"),
            _scene("Church organ loft viewed from below, pipes towering, candle on rail", "Organ loft above nave, carved wooden rail, pipes in shadow", "Candle on rail, light filtering up from nave below", "Low angle from nave, 24mm, pipes towering", "Gold pipes, dark shadow, warm candle", "majestic, musical, elevated"),
            _scene("Snow-covered churchyard, oldest headstone with carol verse barely visible", "Country churchyard, iron fence, bare trees, path to church door", "Soft overcast, snow muting all color to gentle tones", "Wide churchyard, 35mm, headstone in foreground", "Gray stone, white snow, muted green moss", "memorial, eternal, quiet"),
            _scene("Celtic cross in churchyard at dusk, Christmas wreath laid at base", "Ancient Celtic cross, snow, church silhouette behind", "Dusk blue light, wreath as only color accent", "Medium cross, 50mm, church blurred behind", "Gray stone cross, green wreath, dusk blue", "sacred, memorial, Celtic"),
            _scene("Church interior during Evensong, candles on altar, choir in stalls", "Cathedral choir stalls, carved wood, altar with white candles", "Candle altar glow, soft blue evening through windows", "Wide from nave center, 35mm, symmetry", "Warm candle gold, dark wood stalls, cool window blue", "Evensong, choral, ancient"),
            _scene("Medieval church door with iron hinges, wreath, snow on threshold", "Heavy oak door, iron strap hinges, stone arch, snow drift", "Soft daylight, warm interior glow through crack", "Medium door, 50mm, threshold as invitation", "Dark oak, iron black, white snow, warm crack gold", "threshold, entering, ancient"),
            _scene("Harp in church corner, strings catching window light, carol sheet on stand", "Side chapel, stone walls, small altar, harp as focal instrument", "Window light on harp strings creating line pattern", "Medium chapel, 50mm, harp centered", "Gold harp, colored window light, gray stone", "ethereal, musical, chapel"),
            _scene("Church crypt entrance with stone stairs descending, candle on wall", "Stone stairs into crypt, arched ceiling, ancient and solemn", "Single wall candle, darkness below, mystery", "Top of stairs looking down, 35mm", "Warm candle, deep shadow, gray stone", "ancient, solemn, deep"),
            _scene("Village gathering outside church after carol service, lanterns, snow", "Church porch, villagers in coats, breath visible, lanterns held", "Lantern warm glow, overcast evening, snow falling gently", "Wide porch group at distance, 35mm", "Warm lantern gold, dark coats, white snow", "community, caroling, together"),
            _scene("Church window from outside at night, stained glass glowing from within", "Exterior church wall, snow on ledge, glass glowing with interior light", "Interior warm glow through stained glass at night", "Exterior medium, 50mm, glass as luminous panel", "Jewel glass colors, dark stone, white snow ledge", "glowing, inviting, artistic"),
            _scene("Piano and cello duet setup in church, two music stands, candles between", "Church transept, two instruments facing, candles on floor between", "Candles between instruments, soft ambient church light", "Wide transept, 35mm, instruments in dialogue", "Warm wood instruments, gold candles, gray stone", "duet, reimagined, sacred space"),
            _scene("Ancient carol manuscript in glass case, church museum corner", "Church display case, old manuscript, explanatory card (no readable text)", "Case internal light, soft museum ambient", "Close on case, 50mm, manuscript as treasure", "Aged parchment gold, glass reflection, dark wood case", "heritage, preserved, treasured"),
            _scene("Church roof covered in snow, gargoyle with snow cap, sky behind", "Gothic church roof detail, stone gargoyle, snow accumulation, sky", "Overcast soft light, snow bright against dark stone", "Low angle on gargoyle, 85mm, sky behind", "Gray stone, white snow cap, pale gray sky", "ancient, weathered, enduring"),
            _scene("Single voice silhouette in church, light from stained glass behind", "Church interior, figure standing in colored light patch, back to camera", "Stained glass backlight creating silhouette and color halo", "Medium silhouette, 50mm, no face visible", "Colored glass halo, dark silhouette, stone floor", "solitary, singing, haloed"),
            _scene("Church at midnight on Christmas Eve, bell ringing, snow falling, light in tower", "Church exterior full view, bell tower lit, snow falling, path lit by lanterns", "Tower window warm gold, lantern path lights, snow visible in light beams", "Wide exterior, 35mm, classic Christmas Eve", "Warm tower gold, white snow, dark sky", "Christmas Eve, ringing, arriving"),
        ],
    },
    "christmas_sleep_ambient": {
        "visual_style": (
            "Deep winter night, snowy cabin, fireplace, moonlight, calm bedroom, "
            "dreamy Christmas sleep, very soft contrast"
        ),
        "default_mood": "deep rest, stillness, dreamy, ultra-calm",
        "scenes": [
            _scene("Snow-covered cabin in deep forest, single window glowing warm", "Remote pine forest, heavy snow on roof, smoke from chimney", "Single warm window against vast dark blue forest and sky", "Wide establishing, 35mm, cabin small in frame", "Dark forest green, warm window gold, white snow", "remote, sheltered, sleeping"),
            _scene("Bedroom with white bedding, moonlight stripe on pillow, snow outside", "Minimal bedroom, white linen, sheer curtain, full moon outside", "Cool moonlight stripe, no other light source", "Medium bedroom, 50mm, ultra soft contrast", "Cool moonlight blue, white bedding, deep shadow", "restful, lunar, still"),
            _scene("Fireplace embers nearly gone, last orange glow, stocking shadow on wall", "Bedroom adjacent to fireplace, embers only, no flame", "Ember glow only, extremely dim and warm", "Close on embers, 85mm, deep shadow surrounding", "Deep orange ember, black shadow, faint wall shadow", "fading, deep night, almost dark"),
            _scene("Snow falling past bedroom window, frost patterns on glass, no people", "Window detail, lace curtain, frost crystals, infinite snow beyond", "Moonlight through snow, frost catching light", "Close on window, 50mm, frost as texture", "Cool blue moonlight, white frost, soft snow", "hypnotic, frozen, peaceful"),
            _scene("Lake frozen under full moon, cabin porch with blanket draped on chair", "Frozen lake reflecting moon, cabin porch, empty rocking chair", "Full moon on ice creating path of light", "Wide lake, 35mm, moon path as leading line", "Cool moonlight silver, dark cabin, white ice", "expansive, lunar, silent"),
            _scene("Night sky with gentle aurora over snowy landscape, no people", "Arctic-lite landscape, snow field, distant treeline, aurora bands", "Soft aurora green-purple, star field, snow reflecting", "Wide landscape, 24mm, aurora as ceiling", "Soft aurora green, deep blue sky, white snow", "cosmic, dreamy, vast"),
            _scene("Baby's nursery at night, mobile slowly turning, snow outside window", "Nursery, white crib, soft mobile, night light dim glow", "Single dim night light, cool window snow-light", "Medium nursery, 35mm, gentle and safe", "Soft night light amber, cool blue window, white crib", "protective, innocent, sleeping"),
            _scene("Hot water bottle on bed, steam barely visible, moonlight on quilt", "Bed detail, quilt folded, hot water bottle, pillow", "Moonlight only, steam barely catching light", "Close bed detail, 50mm, ultra soft", "Cool moonlight, warm bottle hint, soft quilt texture", "comforting, warm-cool contrast, restful"),
            _scene("Snow-laden pine branch close-up, snow falling gently, dark background", "Forest detail, single branch, heavy snow load, falling flakes", "No direct light, ambient moon glow on snow", "Macro branch, 100mm, dark background", "White snow, dark green pine, black background", "minimal, natural, breathing"),
            _scene("Empty hammock on cabin porch, snow on ropes, forest silence", "Porch hammock, snow accumulated, forest beyond, no wind", "Flat overcast light, no shadows, ultra soft", "Medium porch, 35mm, hammock as invitation to rest", "Soft gray light, white snow, muted green forest", "still, waiting, suspended"),
            _scene("Clouds drifting over moon, light pulsing softly on snowy roof", "Roof detail from below, snow on shingles, moon behind thin cloud", "Moonlight pulsing soft as cloud passes", "Low angle roof, 50mm, moon behind cloud", "Soft pulsing silver, dark shingle, white snow", "rhythmic, breathing, hypnotic"),
            _scene("Indoor plant on windowsill, snow outside, condensation on glass", "Windowsill detail, simple plant, condensation droplets, snow beyond", "Diffused window light, condensation catching soft glow", "Close windowsill, 50mm, droplets as texture", "Soft green plant, white condensation, cool blue snow", "quiet, living, gentle"),
            _scene("Path of footprints in snow leading to cabin, moonlit, no person visible", "Snow path through trees to cabin door, footprints only evidence", "Moonlight on footprints creating shadow texture", "Following footprints perspective, 35mm, path as journey", "Cool moonlight blue, white footprint shadows", "journey completed, arrived, rest"),
            _scene("Stack of blankets on bed corner, knit texture, snow light from window", "Bed corner detail, folded blankets, knit throw, window snow-light", "Soft window snow-light on knit texture", "Close texture, 85mm, tactile and soft", "Cream knit, cool window light, soft shadow", "tactile, warm, layered comfort"),
            _scene("Icicles on cabin eave, moon behind, dripping slowly", "Eave detail, icicles backlit by moon, drip catching light", "Moon backlight through icicle, drip as moment", "Close icicles, 85mm, moon as backlight", "Clear icicle, cool moon white, dark eave", "frozen, melting, time passing slowly"),
            _scene("Stars reflected in still pond beside cabin, perfect mirror", "Pond edge, cabin reflected, stars reflected, snow on banks", "Star and cabin reflection, no wind, perfect stillness", "Wide pond, 35mm, reflection as mirror", "Dark pond, white stars reflected, black banks", "mirror, still, infinite"),
            _scene("Sleep mask and earplugs on nightstand, candle stub, book closed", "Nightstand still life, sleep aids, closed book, extinguished candle", "Extinguished candle wisp smoke, moonlight on objects", "Close nightstand, 50mm, objects as sleep ritual", "Dark wood, white sleep mask, faint smoke wisp", "ritual, prepared, surrendering to sleep"),
            _scene("Snow falling on sleeping cat curled on windowsill, no human", "Cat on windowsill, snow beyond, warm interior implied", "Soft interior warmth on cat, cool snow beyond glass", "Medium cat, 50mm, peaceful animal sleep", "Warm cat fur, cool blue window, white snow", "innocent, animal peace, warmth"),
            _scene("Dawn barely beginning, horizon pink line, cabin still dark, world waking slowly", "Landscape horizon, cabin silhouette, faintest pink dawn line", "Single pink horizon line, everything else still dark blue", "Wide horizon, 35mm, minimal light", "Faint pink horizon, dark blue world, black cabin silhouette", "almost dawn, deepest sleep ending, gentle"),
            _scene("Abstract soft bokeh of Christmas lights completely out of focus, dreamy", "Pure bokeh, no identifiable objects, Christmas light colors blurred", "Completely defocused light orbs, no sharp detail anywhere", "Fully defocused, 85mm, abstract color field", "Soft red-green-gold orbs, dark background, no sharp edges", "abstract, hypnotic, pre-sleep"),
        ],
    },
    "christmas_lofi_city": {
        "visual_style": (
            "Lo-fi NYC Christmas night, cozy cafe window, falling snow, taxi lights, "
            "apartment room, vinyl player, chill city mood"
        ),
        "default_mood": "dreamy, nostalgic, lazy, golden-hour chill",
        "scenes": [
            _scene("Cafe window from inside, rain or snow on glass, city lights bokeh, empty cup", "Corner cafe, wooden table, empty coffee cup, notebook, snow on window", "Warm cafe interior, cool city bokeh through wet glass", "Through window from inside, 50mm, bokeh heavy", "Warm cafe amber, cool city bokeh, wet glass texture", "contemplative, lo-fi, urban"),
            _scene("Vinyl record spinning on turntable, Christmas lights bokeh behind", "Apartment desk setup, turntable, plant, string lights on shelf", "Warm desk lamp, string light bokeh, turntable in motion", "Close turntable, 50mm, heavy bokeh background", "Warm vinyl black, gold bokeh, green plant", "tactile, nostalgic, chill"),
            _scene("NYC subway car empty late night, Christmas ad poster (no readable text), snow visible at station", "Empty subway car, fluorescent light, single passenger implied by coat on seat", "Fluorescent cool with warm accent from passing station lights", "Inside subway, 35mm, empty and late-night", "Fluorescent white, warm station flash, red seat", "transit, solitary, urban"),
            _scene("Apartment window with vinyl player visible, Empire State Building through snow", "Brooklyn apartment window view, turntable on sill, skyline beyond", "Interior warm, skyline cool through snow, vinyl as foreground", "From inside apartment, 35mm, layered depth", "Warm interior, cool skyline, white snow", "layered, iconic, chill"),
            _scene("Late-night bodega with Christmas lights, cat on counter, snow outside", "NYC bodega interior, fluorescent, Christmas garland, cat sleeping on counter", "Fluorescent practical, garland warm accent, snow visible through door", "Medium bodega, 35mm, authentic NYC", "Fluorescent white, warm garland, colorful products", "authentic, late-night, NYC"),
            _scene("Study desk with laptop closed, sketchbook, coffee, snow on window", "Student/artist desk, closed laptop, open sketchbook, mug, window snow", "Desk lamp warm pool, cool window snow-light", "Overhead desk, 35mm, flat lay angle", "Warm lamp pool, cool window, cream paper", "creative, paused, studious"),
            _scene("Fire escape with string lights, view of snowy street below, mug on rail", "Fire escape landing, string lights wrapped on rail, street below", "String lights warm, street cool below, steam from mug", "From fire escape looking down, 35mm", "Warm string lights, cool street, white steam", "elevated, cozy, observing"),
            _scene("Laundromat at night, Christmas lights on machine, snow on window", "Empty laundromat, spinning dryer, Christmas lights draped on machine", "Fluorescent and dryer window glow, Christmas lights warm accent", "Medium laundromat, 35mm, mundane made magical", "Fluorescent white, warm dryer orange, red-green lights", "mundane, magical, urban"),
            _scene("Bookshop window with Christmas display, snow outside, warm interior glow", "Independent bookshop, display of books, warm interior, snow on glass", "Interior warm through window, snow on exterior glass", "Through window from street, 50mm, steam or snow on glass", "Warm interior gold, cool exterior blue, white snow", "literary, cozy, inviting"),
            _scene("Rooftop water tower with Christmas lights wrapped, skyline behind", "Classic NYC rooftop, water tower with lights, deck chair, blanket", "String lights on tower warm, skyline cool behind", "Low angle rooftop, 35mm, tower as subject", "Warm string gold, cool skyline, dark rooftop", "iconic, elevated, chill"),
            _scene("Pizza box on table, half-eaten slice, Christmas movie on TV (blurred), snow outside", "Apartment living room, casual mess, TV glow, window snow", "TV cool glow, warm practical lamp, window snow-light", "Medium living room, 35mm, lived-in authenticity", "TV blue glow, warm lamp, cool window", "casual, lazy, comfortable"),
            _scene("Snow falling on empty Washington Square arch, Christmas lights on trees", "Washington Square Park, arch, bare trees with lights, no crowd", "Park lamps warm, snow falling, arch lit softly", "Wide park, 35mm, arch centered", "Warm park lamps, white snow, gray arch stone", "iconic, quiet, downtown"),
            _scene("Analog clock showing late hour, bedside, snow light on ceiling", "Bedroom detail, analog alarm clock, snow light pattern on ceiling", "Clock face dim glow, snow light pattern from window", "Close bedside, 50mm, time and light", "Dim clock glow, cool ceiling pattern, dark room", "late, drowsy, time passing"),
            _scene("Skateboard on apartment floor, Christmas tree in corner, window snow", "Young adult apartment, skateboard propped, small tree, casual mess", "Tree lights warm, window cool, floor lamp practical", "Wide apartment, 35mm, youth and chill", "Warm tree, cool window, casual clutter", "youthful, casual, urban"),
            _scene("Deli counter at night, steam from soup, Christmas lights, empty stools", "Classic NYC deli, soup urn steaming, stools empty, garland on counter", "Steam backlit, fluorescent practical, garland warm", "Medium deli counter, 35mm, steam as atmosphere", "Steam white, warm soup amber, fluorescent cool", "comfort food, late-night, warm"),
            _scene("Polaroid photos on wall, Christmas string lights, snow out window", "Apartment wall collage, polaroids, string lights, window with snow", "String lights on photos, window cool contrast", "Medium wall, 35mm, memory and light", "Warm string gold, colorful polaroids, cool window", "memories, personal, nostalgic"),
            _scene("Yellow taxi in snow, shot from above, roof light glowing", "Aerial or high-angle taxi in snowy street, roof light on", "Taxi roof light warm, street cool, snow white", "High angle, 50mm, taxi as lone subject", "Yellow taxi, warm roof light, white snow street", "iconic, solitary, urban"),
            _scene("Balcony with folding chair, blanket, thermos, overlooking Christmas-lit street", "Apartment balcony, minimal setup, street decorations below", "Street lights warm below, cool night air, thermos steam", "From balcony looking down, 35mm", "Warm street below, cool balcony, white steam", "observing, comfortable, elevated"),
            _scene("Record store window with Christmas vinyl display, snow on awning", "Independent record shop, vinyl in window, neon OPEN, snow on awning", "Window display lit warm, neon accent, snow on awning", "Street level window, 50mm, display as art", "Warm display, neon red, white snow awning", "musical, curated, inviting"),
            _scene("Dawn over NYC from apartment window, Christmas lights still on, quiet city", "Same apartment window as night scenes, now soft dawn, lights still lit", "Dawn pink mixing with remaining Christmas lights", "Wide window, 35mm, transition moment", "Pink dawn, warm remaining lights, cool blue city", "transition, quiet, new day"),
        ],
    },
}


def _format_scene_file(
    *,
    album_title: str,
    category: str,
    scene_key: str,
    visual_style: str,
    default_mood: str,
    scene_data: dict[str, str],
    scene_num: int,
) -> str:
    mood = scene_data.get("mood") or default_mood
    negative = f"{GLOBAL_NEGATIVE}, {scene_data.get('extra_negative', '')}".strip(", ")
    prompt_line = (
        f"{scene_data['subject']}. {scene_data['environment']}. "
        f"{scene_data['lighting']}. {scene_data['camera']}. "
        f"{GLOBAL_STYLE}."
    )
    lines = [
        f"album_title: {album_title}",
        f"category: {category}",
        f"scene: {scene_key}",
        f"mood: {mood}",
        f"visual_style: {visual_style}",
        f"subject: {scene_data['subject']}",
        f"environment: {scene_data['environment']}",
        f"lighting: {scene_data['lighting']}",
        f"camera: {scene_data['camera']}",
        f"color_palette: {scene_data['color_palette']}",
        f"negative_prompt: {negative}",
        "",
        "--- generation prompt ---",
        prompt_line,
    ]
    return "\n".join(lines) + "\n"


def _load_albums() -> dict[str, dict[str, Any]]:
    catalog = json.loads(CATALOG.read_text())
    found: dict[str, dict[str, Any]] = {}
    for album in catalog.get("albums", []):
        cat = album.get("category")
        if cat in TARGET_CATEGORIES:
            found[cat] = album
    return found


def generate(*, dry_run: bool = False) -> dict[str, Any]:
    albums = _load_albums()
    missing = [c for c in TARGET_CATEGORIES if c not in albums]
    processed: list[dict[str, Any]] = []
    total_files = 0

    if not dry_run:
        OUT_ROOT.mkdir(parents=True, exist_ok=True)

    for cat in TARGET_CATEGORIES:
        album = albums.get(cat)
        if not album:
            continue
        album_title = album.get("album_title") or cat
        scene_key = album.get("scene") or ""
        voice = album.get("voice") or ""
        pack = CATEGORY_SCENES.get(cat)
        if not pack:
            continue

        prompt_dir = OUT_ROOT / cat
        if not dry_run:
            if prompt_dir.exists():
                shutil.rmtree(prompt_dir)
            prompt_dir.mkdir(parents=True)

        for i, scene_data in enumerate(pack["scenes"][:PROMPTS_PER_CATEGORY], 1):
            content = _format_scene_file(
                album_title=album_title,
                category=cat,
                scene_key=scene_key,
                visual_style=pack["visual_style"],
                default_mood=pack["default_mood"],
                scene_data=scene_data,
                scene_num=i,
            )
            fname = f"scene_{i:02d}.txt"
            if not dry_run:
                (prompt_dir / fname).write_text(content, encoding="utf-8")
            total_files += 1

        processed.append({
            "category": cat,
            "album_title": album_title,
            "scene": scene_key,
            "voice": voice,
            "prompt_dir": str(prompt_dir.relative_to(REPO)),
            "prompt_count": min(len(pack["scenes"]), PROMPTS_PER_CATEGORY),
        })

    manifest = {
        "theme": "christmas",
        "version": VERSION,
        "total_categories": len(processed),
        "prompts_per_category": PROMPTS_PER_CATEGORY,
        "categories": processed,
    }
    if not dry_run:
        MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    status = "ok" if not missing else "warning"
    if missing:
        status = "warning"
    if not processed:
        status = "error"

    return {
        "processed_categories": [p["category"] for p in processed],
        "total_prompt_files": total_files,
        "manifest_path": str(MANIFEST.relative_to(REPO)),
        "missing_categories": missing,
        "status": status,
    }


def main() -> int:
    dry_run = "--dry-run" in sys.argv
    result = generate(dry_run=dry_run)
    print(f"status: {result['status']}")
    print(f"processed_categories ({len(result['processed_categories'])}):")
    for cat in result["processed_categories"]:
        print(f"  - {cat}")
    print(f"total_prompt_files: {result['total_prompt_files']}")
    print(f"manifest_path: {result['manifest_path']}")
    if result["missing_categories"]:
        print(f"WARNING missing_categories: {result['missing_categories']}")
    else:
        print("missing_categories: (none)")
    return 0 if result["status"] != "error" else 1


if __name__ == "__main__":
    raise SystemExit(main())
