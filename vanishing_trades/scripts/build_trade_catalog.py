#!/usr/bin/env python3
"""生成 trades_catalog.json：内置 60+ 消失职业、自动打分排序、导出 batch 队列。"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CATALOG_PATH = REPO / "data/trades/trades_catalog.json"
QUEUE_COLUMNS = (
    "trade",
    "lang",
    "skip_upscale",
    "generate_thumbnail",
    "thumbnail_mode",
    "ken_burns",
    "skip_upload",
    "upload_thumbnail",
    "status",
    "started_at",
    "finished_at",
    "error",
    "output_path",
    "thumbnail_path",
)

# 将 pipeline 加入 path
sys.path.insert(0, str(REPO))
from pipeline.catalog import compute_priority_score  # noqa: E402


def _entry(
    trade: str,
    title_en: str,
    title_zh: str,
    era: str,
    keywords: list[str],
    archive_queries: list[str],
    notes: str,
    context: str,
    visual: int,
    story: int,
    nostalgia: int,
    archive: int,
    youtube: int,
    difficulty: int,
) -> dict:
    return {
        "trade": trade,
        "title_en": title_en,
        "title_zh": title_zh,
        "era": era,
        "context": context,
        "keywords": keywords,
        "archive_queries": archive_queries,
        "visual_strength": visual,
        "story_strength": story,
        "nostalgia_score": nostalgia,
        "archive_availability": archive,
        "youtube_potential": youtube,
        "difficulty": difficulty,
        "notes": notes,
    }


# ---------------------------------------------------------------------------
# 内置选题（60 个）
# ---------------------------------------------------------------------------
TRADE_SPECS: list[dict] = [
    # ---- 高优先级 ----
    _entry("iceman", "Iceman", "送冰人", "1900s-1950s",
           ["ice delivery", "ice deliveryman", "ice wagon", "ice industry", "refrigeration"],
           ["ICE INDUSTRIES ice delivery", "ice delivery wagon", "ice cart street delivery", "refrigeration before electric refrigerator"],
           "Strong visual and emotional contrast before refrigerators.",
           "在家用电冰箱普及前，送冰人背着冰块走街串巷，是城市夏日不可或缺的风景。电冰箱普及后，这一行迅速消失。",
           5, 5, 5, 4, 5, 2),
    _entry("milkman", "Milkman", "送奶工", "1920s-1960s",
           ["milk delivery", "dairy wagon", "bottle milk"],
           ["milk delivery", "milkman wagon", "dairy delivery"],
           "Daily neighborhood ritual vanished with supermarkets.",
           "送奶工清晨推着马车或开车配送鲜奶，是美国家庭生活的象征。超市与冷藏链取代了这一职业。",
           5, 5, 5, 4, 5, 2),
    _entry("elevator_operator", "Elevator Operator", "电梯操作员", "1920s-1960s",
           ["elevator operator", "department store", "skyscraper"],
           ["elevator operator", "department store elevator", "manual elevator"],
           "Iconic urban luxury before automation.",
           "摩天大楼里的电梯曾需专人操控，操作员记得每位常客。自动电梯普及后职业消失。",
           5, 5, 5, 4, 5, 2),
    _entry("switchboard_operator", "Switchboard Operator", "电话接线员", "1900s-1970s",
           ["switchboard", "telephone operator", "manual exchange"],
           ["telephone switchboard operator", "manual telephone exchange", "switchboard operator"],
           "Women at the heart of city communication networks.",
           "每通电话曾靠接线员手动插拔线缆接通，几乎全由女性承担。程控交换技术后岗位退场。",
           5, 5, 5, 4, 5, 2),
    _entry("newsboy", "Newsboy", "报童", "1890s-1940s",
           ["newsboy", "newspaper delivery", "street vendor"],
           ["newsboy", "newspaper boy", "street news vendor"],
           "Street-level media distribution before radio dominance.",
           "报童在街头叫卖报纸，是许多城市少年第一份打工。广播与自动售报机改变了信息传播方式。",
           5, 4, 5, 4, 4, 2),
    _entry("shoe_shiner", "Shoe Shiner", "擦鞋匠", "1900s-1960s",
           ["shoe shine", "bootblack", "street shoeshine"],
           ["shoe shiner", "bootblack", "shoeshine stand"],
           "Street craft and dignity in urban corners.",
           "擦鞋匠在街角为路人擦亮皮鞋，是城市街头经济的一部分。廉价鞋与快节奏生活使其衰落。",
           4, 4, 5, 3, 4, 2),
    _entry("rag_and_bone_man", "Rag-and-Bone Man", "收破烂的", "1800s-1960s",
           ["rag and bone", "junk dealer", "scrap collector"],
           ["rag and bone man", "junk dealer", "scrap collector wagon"],
           "Recycling before the word existed.",
           "收破烂者驾着马车回收旧物与废料，是早期循环经济的一环。市政垃圾系统与废品站取代了他们。",
           4, 4, 4, 3, 4, 2),
    _entry("lamplighter", "Lamplighter", "点灯人", "1800s-1920s",
           ["lamplighter", "gas lamp", "street lighting"],
           ["lamplighter", "gas street lamp", "street lamp lighter"],
           "Twilight ritual before electric grids.",
           "煤气灯时代，点灯人黄昏点亮、拂晓熄灭路灯。电气照明普及后成为历史。",
           5, 4, 5, 3, 4, 2),
    _entry("streetcar_conductor", "Streetcar Conductor", "有轨电车售票员", "1890s-1950s",
           ["streetcar", "tram conductor", "trolley"],
           ["streetcar conductor", "tram conductor", "trolley car"],
           "Public transit human touch before automation.",
           "有轨电车上的售票员与司机是城市公共交通的面孔。公交车与地铁自动化后岗位减少。",
           5, 4, 4, 4, 4, 2),
    _entry("railroad_fireman", "Railroad Fireman", "铁路司炉", "1850s-1950s",
           ["railroad fireman", "steam locomotive", "coal train"],
           ["railroad fireman", "steam locomotive", "train fireman"],
           "Steam age muscle and danger on the rails.",
           "蒸汽机车需要司炉向锅炉添煤，是铁路时代最艰苦的岗位之一。柴油与电力机车取代蒸汽后消失。",
           5, 5, 4, 4, 4, 3),
    _entry("telephone_linemen", "Telephone Lineman", "电话架线工", "1900s-1970s",
           ["lineman", "telephone poles", "utility worker"],
           ["telephone lineman", "utility pole worker", "lineman climbing pole"],
           "Heroes on poles wiring the nation.",
           "电话架线工攀爬电线杆铺设线路，连接城市通讯网络。技术进步与自动化减少了人力需求。",
           5, 4, 4, 3, 4, 3),
    _entry("telegram_messenger", "Telegram Messenger", "电报送信员", "1850s-1970s",
           ["telegram", "telegraph messenger", "Western Union"],
           ["telegram messenger", "telegraph delivery", "Western Union messenger"],
           "Urgent news on paper before the telephone age matured.",
           "电报送信员奔跑于城市街巷递送电报，是信息高速传递的象征。电话与互联网终结了电报时代。",
           4, 5, 4, 3, 4, 2),
    _entry("coal_deliveryman", "Coal Deliveryman", "送煤工", "1800s-1950s",
           ["coal delivery", "coal wagon", "heating coal"],
           ["coal delivery", "coal wagon", "coal man delivery"],
           "Winter survival labor before central heating.",
           "家家户户靠煤炉取暖，送煤工将煤块扛进地下室。天然气与集中供暖改变了家庭能源方式。",
           5, 4, 4, 3, 4, 2),
    _entry("knife_grinder", "Knife Grinder", "磨刀匠", "1800s-1960s",
           ["knife grinder", "sharpening wheel", "street craft"],
           ["knife grinder", "sharpening wheel street", "mobile grinder"],
           "Mobile craftsman with a grinding wheel.",
           "磨刀匠推着磨石车走街串巷，为家庭刀具恢复锋利。廉价替换品与电动磨刀器使其衰落。",
           4, 4, 4, 3, 3, 2),
    _entry("organ_grinder", "Organ Grinder", "手摇风琴师", "1850s-1930s",
           ["organ grinder", "street music", "monkey organ"],
           ["organ grinder", "street organ grinder", "hand organ street"],
           "Street music and performance before recorded sound.",
           "手摇风琴师在街头演奏，有时带着猴子吸引观众。广播与唱片机改变了街头娱乐。",
           4, 4, 5, 3, 4, 2),
    _entry("ice_cutter", "Ice Cutter", "采冰人", "1800s-1930s",
           ["ice cutting", "frozen lake", "ice harvest"],
           ["ice cutting lake", "ice harvest", "ice cutter"],
           "Harvesting winter lakes for summer cities.",
           "采冰人在冰冻湖面上切割冰块，供城市冷藏与工业使用。机械制冷技术终结了天然采冰业。",
           5, 4, 4, 3, 4, 3),
    _entry("typist", "Typist", "打字员", "1900s-1980s",
           ["typist", "typewriter", "office clerk"],
           ["typist typewriter", "office typing", "secretary typing"],
           "Office revolution built on keystrokes.",
           "打字员是办公室现代化的象征，女性大量进入白领岗位。个人电脑与语音输入取代了这一职业。",
           4, 4, 4, 4, 4, 2),
    _entry("stenographer", "Stenographer", "速记员", "1870s-1980s",
           ["stenographer", "shorthand", "court reporter"],
           ["stenographer shorthand", "court stenographer", "shorthand writer"],
           "Capturing speech at impossible speed.",
           "速记员用速记符号记录会议与法庭发言。录音与自动转写技术使其逐渐过时。",
           4, 4, 3, 3, 3, 2),
    _entry("photo_booth_operator", "Photo Booth Operator", "照相亭操作员", "1920s-1970s",
           ["photo booth", "vintage photography", "strip photos"],
           ["photo booth", "vintage photo booth", "automatic photo machine"],
           "Instant portraits before smartphone cameras.",
           "街头照相亭提供即拍即得的小照片，是城市生活的趣味记忆。数码相机与手机自拍使其衰落。",
           4, 3, 5, 3, 4, 2),
    _entry("pinsetter", "Pinsetter", "保龄球摆瓶童", "1900s-1950s",
           ["pinsetter", "bowling alley", "pin boy"],
           ["bowling pinsetter", "pin boy bowling", "bowling alley pins"],
           "Teen labor in America's bowling boom.",
           "保龄球馆雇用少年在球道尽头摆瓶，1950年代自动摆瓶机普及后消失。",
           4, 4, 4, 3, 4, 2),
    # ---- 中优先级 ----
    _entry("blacksmith", "Blacksmith", "铁匠", "1700s-1950s",
           ["blacksmith", "forge", "ironwork"],
           ["blacksmith forge", "vintage blacksmith", "iron smith"],
           "Craft at the heart of the industrial age.",
           "铁匠锻造马蹄铁、工具与门闩，是村镇不可或缺的工匠。工业化量产与汽车时代改变了需求。",
           4, 4, 4, 3, 4, 3),
    _entry("cooper", "Cooper", "箍桶匠", "1700s-1950s",
           ["cooper", "barrel maker", "wooden barrel"],
           ["cooper barrel maker", "wooden barrel craft", "cooper workshop"],
           "Barrels moved everything before plastic.",
           "箍桶匠制作木桶储存与运输粮食、酒类与货物。金属桶与塑料容器取代木桶后衰落。",
           4, 3, 4, 3, 3, 3),
    _entry("cobbler", "Cobbler", "修鞋匠", "1800s-1970s",
           ["cobbler", "shoe repair", "leather craft"],
           ["cobbler shoe repair", "shoe mender", "leather shoe repair"],
           "Repair culture before disposable fashion.",
           "修鞋匠修补皮鞋延长使用寿命，是节俭时代的工匠。快时尚与廉价鞋使修鞋业萎缩。",
           4, 4, 4, 3, 3, 3),
    _entry("tailor", "Tailor", "裁缝", "1700s-present",
           ["tailor", "bespoke suit", "seamstress"],
           ["tailor shop", "bespoke tailor", "vintage tailor"],
           "Custom fit before mass manufacturing.",
           "裁缝量身定制服装，是体面与身份的象征。成衣工业与快时尚改变了穿衣方式。",
           4, 4, 3, 3, 3, 3),
    _entry("watch_repairer", "Watch Repairer", "钟表修理工", "1800s-1990s",
           ["watch repair", "horologist", "pocket watch"],
           ["watch repair", "watchmaker repair", "pocket watch repair"],
           "Precision craft on every wrist.",
           "钟表修理工维护精密机械表，是小镇商业街上常见的小店。石英表与智能手表冲击了行业。",
           3, 3, 4, 3, 3, 3),
    _entry("clockmaker", "Clockmaker", "钟表匠", "1700s-1950s",
           ["clockmaker", "tower clock", "mechanical clock"],
           ["clockmaker", "tower clock repair", "mechanical clock workshop"],
           "Timekeeping as high craft.",
           "钟表匠制作与维修机械钟表，从怀表到教堂钟楼。电子计时普及后传统钟表匠减少。",
           3, 3, 4, 3, 3, 3),
    _entry("printer", "Printer", "印刷工", "1800s-1980s",
           ["printer", "printing press", "letterpress"],
           ["printing press worker", "vintage printer", "letterpress printing"],
           "Ink and paper powered information.",
           "印刷工操作印刷机生产书籍、报纸与传单。数字印刷与桌面出版改变了行业。",
           4, 3, 3, 4, 3, 3),
    _entry("typesetter", "Typesetter", "排字工", "1800s-1980s",
           ["typesetter", "hot metal typesetting", "Linotype"],
           ["typesetter Linotype", "hot metal typesetting", "printing typesetter"],
           "Arranging letters one by one for the press.",
           "排字工在印刷机上排列铅字，是报纸出版的核心环节。电脑排版使其成为历史。",
           4, 3, 3, 3, 3, 3),
    _entry("bookbinder", "Bookbinder", "装订工", "1700s-1980s",
           ["bookbinder", "hand binding", "leather book"],
           ["bookbinder workshop", "hand book binding", "leather book binding"],
           "Books as crafted objects.",
           "装订工手工缝制书页与封面，使书籍经久耐用。工业化装订与电子书减少了需求。",
           3, 3, 4, 3, 3, 3),
    _entry("radio_repairman", "Radio Repairman", "收音机修理工", "1920s-1980s",
           ["radio repair", "vintage radio", "electronics repair"],
           ["radio repair", "vintage radio repair", "electronics repair shop"],
           "Fixing the voice of the nation.",
           "收音机修理工维修家庭收音机，是电器时代的新兴职业。一次性电子产品和集成电路使其衰落。",
           3, 3, 4, 3, 3, 3),
    _entry("tv_repairman", "TV Repairman", "电视修理工", "1950s-1990s",
           ["TV repair", "television repair", "electronics"],
           ["television repair", "TV repairman", "vintage television repair"],
           "Home entertainment guardian.",
           "电视修理工上门维修电视机，是黄金年代美国家庭的常客。平板电视与低价替换使行业萎缩。",
           3, 3, 4, 3, 4, 3),
    _entry("door_to_door_salesman", "Door-to-Door Salesman", "上门推销员", "1920s-1980s",
           ["door to door salesman", "traveling salesman", "sales pitch"],
           ["door to door salesman", "traveling salesman", "door salesman vintage"],
           "Personal sales before e-commerce.",
           "上门推销员携带样品挨家推销，是美国商业文化的一部分。超市、电话营销与电商取代了这一模式。",
           3, 4, 4, 3, 4, 2),
    _entry("full_service_gas_attendant", "Gas Station Attendant", "加油站服务员", "1920s-1980s",
           ["gas station attendant", "full service gas", "petrol pump"],
           ["gas station attendant", "full service gas station", "petrol pump attendant"],
           "Full service before self-serve pumps.",
           "加油站服务员为车辆加油、擦窗、检查机油。自助加油与便利店模式使其几乎消失。",
           4, 3, 4, 3, 4, 2),
    _entry("movie_projectionist", "Movie Projectionist", "电影放映员", "1900s-2000s",
           ["projectionist", "film projector", "cinema booth"],
           ["movie projectionist", "film projector booth", "cinema projectionist"],
           "Magic behind the silver screen.",
           "放映员在放映室操作胶片放映机，是电影院幕后英雄。数字放映与自动化淘汰了胶片时代。",
           4, 4, 4, 4, 4, 3),
    _entry("film_developer", "Film Developer", "胶片冲洗师", "1900s-2000s",
           ["film developer", "photo lab", "darkroom"],
           ["film developing lab", "photo darkroom", "film processing"],
           "Chemistry turning light into memory.",
           "胶片冲洗师在暗房里将底片变成照片。数码相机与手机拍照终结了大众冲洗需求。",
           3, 3, 4, 3, 3, 3),
    _entry("newspaper_printer", "Newspaper Printer", "报纸印刷工", "1800s-2000s",
           ["newspaper press", "printing factory", "newsprint"],
           ["newspaper printing press", "newsprint factory", "rotary press newspaper"],
           "Midnight presses feeding morning readers.",
           "报纸印刷工在轮转印刷机上生产日报，是新闻产业的基石。互联网新闻冲击了纸质媒体。",
           4, 3, 3, 4, 3, 3),
    _entry("camera_repairman", "Camera Repairman", "相机修理工", "1900s-1990s",
           ["camera repair", "vintage camera", "photography shop"],
           ["camera repair shop", "vintage camera repair", "photography repair"],
           "Keeping lenses and shutters alive.",
           "相机修理工维护胶片相机与镜头，是摄影爱好者的依靠。数码时代使维修需求锐减。",
           3, 3, 3, 3, 3, 3),
    _entry("cigarette_girl", "Cigarette Girl", "售烟女郎", "1920s-1960s",
           ["cigarette girl", "nightclub", "vintage hospitality"],
           ["cigarette girl nightclub", "cigarette vending girl", "vintage nightclub"],
           "Glamour and smoke in nightlife culture.",
           "夜总会与影院中的售烟女郎携带烟盒供客人购买。自动售烟机与健康法规使其消失。",
           4, 3, 5, 2, 4, 2),
    _entry("hat_maker", "Hat Maker", "制帽匠", "1800s-1960s",
           ["hat maker", "millinery", "fedora"],
           ["hat maker workshop", "hat manufacturing", "vintage hat shop"],
           "Hats as daily essential before casual dress.",
           "制帽匠制作礼帽与时装帽，是绅士与淑女装扮的重要组成。休闲着装文化使日常戴帽习惯衰落。",
           3, 3, 4, 2, 3, 3),
    _entry("milliner", "Milliner", "女帽匠", "1800s-1960s",
           ["milliner", "women's hats", "fashion hats"],
           ["milliner shop", "women hat maker", "vintage millinery"],
           "Elegance perched on every head.",
           "女帽匠为女性设计装饰帽饰，是时装产业的重要分支。帽子从日常必需品变为偶尔配饰。",
           3, 3, 4, 2, 3, 3),
    # ---- 补充职业 ----
    _entry("weaver", "Weaver", "织布工", "1700s-1950s",
           ["weaver", "loom", "textile factory"],
           ["weaver loom", "textile weaving", "hand loom weaving"],
           "Handloom to factory floor.",
           "织布工操作织机生产布料，是纺织工业的基础。机械化大工厂取代了家庭手工织布。",
           3, 3, 3, 3, 3, 3),
    _entry("spinner", "Spinner", "纺纱工", "1700s-1950s",
           ["spinner", "spinning wheel", "cotton mill"],
           ["spinning wheel", "cotton spinner", "textile spinner"],
           "Thread from fiber before industrial mills.",
           "纺纱工将纤维纺成线，是纺织链的第一环。自动化纺纱机与海外代工改变了产业格局。",
           3, 3, 3, 3, 3, 3),
    _entry("tanner", "Tanner", "制革工", "1700s-1950s",
           ["tanner", "leather tanning", "hide processing"],
           ["leather tanner", "tanning workshop", "hide processing"],
           "Transforming hides into leather.",
           "制革工将生皮加工成皮革，气味与技艺并存的传统工艺。合成材料与海外工厂减少了本地需求。",
           3, 3, 3, 2, 3, 4),
    _entry("furrier", "Furrier", "皮货商", "1800s-1980s",
           ["furrier", "fur coat", "leather trade"],
           ["furrier shop", "fur coat maker", "vintage furrier"],
           "Luxury warmth before ethical fashion shifts.",
           "皮货商制作与翻新皮草大衣，是寒冷地区的奢侈品行业。动物保护意识与合成面料冲击了市场。",
           3, 3, 4, 2, 3, 3),
    _entry("saddler", "Saddler", "鞍匠", "1700s-1950s",
           ["saddler", "saddle maker", "horse tack"],
           ["saddler workshop", "saddle maker", "horse saddle craft"],
           "Craft for the horse-powered world.",
           "鞍匠制作马鞍与马具，是马车与骑兵时代的关键工匠。汽车普及使马匹退出日常交通。",
           3, 3, 4, 2, 3, 3),
    _entry("wheelwright", "Wheelwright", "车轮匠", "1700s-1920s",
           ["wheelwright", "wooden wheel", "carriage maker"],
           ["wheelwright workshop", "wooden wheel maker", "carriage wheel"],
           "Wooden wheels for wagons and carriages.",
           "车轮匠制作木制车轮，是马车与货车不可或缺的工匠。橡胶轮胎与钢圈车轮取代木轮。",
           3, 3, 3, 2, 3, 3),
    _entry("cartwright", "Cartwright", "造车匠", "1700s-1920s",
           ["cartwright", "wagon maker", "wooden cart"],
           ["cartwright wagon", "wagon maker", "wooden cart builder"],
           "Building the vehicles of commerce.",
           "造车匠制作马车与货车，支撑陆路货运与出行。汽车工业与钢制车身终结了木制马车时代。",
           3, 3, 3, 2, 3, 3),
    _entry("glassblower", "Glassblower", "吹玻璃工", "1700s-present",
           ["glassblower", "glass workshop", "artisan glass"],
           ["glassblower workshop", "glass blowing craft", "artisan glass maker"],
           "Molten sand shaped by breath and skill.",
           "吹玻璃工用嘴吹制玻璃瓶与器皿，是精细手工的代表。机器吹制与注塑大幅降低了成本。",
           4, 3, 3, 2, 3, 3),
    _entry("sign_painter", "Sign Painter", "招牌绘制师", "1800s-1980s",
           ["sign painter", "hand painted sign", "storefront lettering"],
           ["sign painter", "hand painted sign", "storefront lettering vintage"],
           "Hand-lettered commerce before vinyl printers.",
           "招牌绘制师为店铺手绘招牌与字体，是街头视觉文化的一部分。电脑喷绘与LED招牌取代了手绘。",
           4, 3, 4, 2, 4, 2),
    _entry("letterpress_operator", "Letterpress Operator", "凸版印刷工", "1800s-1980s",
           ["letterpress", "printing press", "typography"],
           ["letterpress printing", "vintage letterpress", "printing press operator"],
           "Ink pressed into paper with weight.",
           "凸版印刷工操作活版印刷机，是书籍与名片生产的方式。 offset 印刷与数字印刷成为主流。",
           3, 3, 3, 3, 3, 3),
    _entry("mimeograph_operator", "Mimeograph Operator", "油印机操作员", "1900s-1980s",
           ["mimeograph", "duplicator", "office copy"],
           ["mimeograph machine", "spirit duplicator", "office copying machine"],
           "Purple-ink copies before photocopiers.",
           "油印机操作员为学校与办公室印制讲义与表格。复印机与打印机使其成为历史。",
           3, 2, 3, 2, 2, 2),
    _entry("dockworker", "Dockworker", "码头工人", "1800s-present",
           ["dockworker", "harbor labor", "cargo loading"],
           ["dockworker harbor", "cargo loading dock", "longshoreman dock"],
           "Muscle at the waterfront.",
           "码头工人装卸船舶货物，是港口经济的基础劳动力。集装箱标准化改变了装卸方式与人力需求。",
           4, 4, 3, 3, 3, 3),
    _entry("longshoreman", "Longshoreman", "码头装卸工", "1800s-present",
           ["longshoreman", "port worker", "cargo crane"],
           ["longshoreman port", "dock laborer", "harbor worker"],
           "Heavy labor where ships meet land.",
           "码头装卸工在港口搬运货物，工会力量强大。自动化起重机与集装箱码头减少了传统人力。",
           4, 4, 3, 3, 3, 3),
    _entry("canning_worker", "Canning Worker", "罐头厂工人", "1880s-1970s",
           ["canning factory", "food processing", "assembly line"],
           ["canning factory worker", "food canning plant", "assembly line food"],
           "Industrial food preservation at scale.",
           "罐头厂工人在流水线封装食品，是食品工业化的缩影。产业升级与外包改变了工厂面貌。",
           3, 3, 3, 3, 3, 3),
    _entry("factory_seamstress", "Factory Seamstress", "工厂缝纫工", "1850s-1980s",
           ["sweatshop", "garment factory", "sewing machine"],
           ["garment factory worker", "sewing machine factory", "textile factory women"],
           "Mass-produced clothing before globalization.",
           "工厂缝纫工在缝纫机上缝制成衣，是服装工业的主力。海外代工与自动化裁剪改变了格局。",
           3, 3, 3, 3, 3, 3),
    _entry("domestic_servant", "Domestic Servant", "家仆", "1700s-1950s",
           ["domestic servant", "housemaid", "servant quarters"],
           ["domestic servant", "housemaid vintage", "servant household"],
           "Invisible labor running grand households.",
           "家仆在大宅中承担清洁、烹饪与杂务，是阶级社会的缩影。双职工家庭与服务外包改变了家政结构。",
           3, 4, 4, 2, 3, 3),
    _entry("butler", "Butler", "管家", "1700s-1950s",
           ["butler", "manservant", "grand house"],
           ["butler service", "vintage butler", "manservant household"],
           "Head of household staff in elite homes.",
           "管家管理豪宅中的仆从与日常事务，是上层阶级生活的象征。社会结构变化使全职管家极为罕见。",
           3, 4, 4, 2, 4, 3),
    _entry("laundress", "Laundress", "洗衣女工", "1800s-1950s",
           ["laundress", "wash house", "laundry worker"],
           ["laundress wash house", "laundry worker vintage", "wash tub laundry"],
           "Washday labor before home appliances.",
           "洗衣女工在洗衣房或河边洗涤衣物，是繁重的体力劳动。洗衣机与干洗店改变了家庭洗衣方式。",
           3, 3, 4, 2, 3, 2),
    _entry("chimney_sweep", "Chimney Sweep", "烟囱清扫工", "1700s-1950s",
           ["chimney sweep", "soot", "coal fireplace"],
           ["chimney sweep", "soot chimney cleaner", "coal fireplace sweep"],
           "Climbing sooty chimneys for clean air.",
           "烟囱清扫工攀爬烟囱清除烟灰，防止火灾。中央供暖与燃气壁炉减少了烟囱需求。",
           4, 3, 4, 2, 4, 3),
    _entry("town_crier", "Town Crier", "城镇公告员", "1600s-1900s",
           ["town crier", "public announcement", "colonial town"],
           ["town crier", "public announcement bell", "colonial town crier"],
           "Voice of news before newspapers.",
           "城镇公告员在街上摇铃宣读公告与新闻，是公共信息传播的早期形式。报纸与广播使其成为历史。",
           3, 4, 4, 2, 3, 2),
]


def build_catalog() -> dict:
    trades = []
    for spec in TRADE_SPECS:
        entry = dict(spec)
        entry["priority_score"] = compute_priority_score(entry)
        trades.append(entry)
    trades.sort(key=lambda t: t["priority_score"], reverse=True)
    return {
        "version": "v1",
        "total_trades": len(trades),
        "trades": trades,
    }


def write_catalog(path: Path = CATALOG_PATH) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    catalog = build_catalog()
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return catalog


def print_top(n: int, catalog: dict) -> None:
    for t in catalog["trades"][:n]:
        print(
            f"{t['trade']:<28} {t['title_en']:<28} {t['title_zh']:<12} "
            f"score={t['priority_score']}"
        )


def export_queue(
    path: Path,
    catalog: dict,
    top: int,
    lang: str,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    langs = ["zh", "en"] if lang == "both" else [lang]
    rows: list[dict[str, str]] = []
    for trade in catalog["trades"][:top]:
        for lg in langs:
            rows.append({
                "trade": trade["trade"],
                "lang": lg,
                "skip_upscale": "true",
                "generate_thumbnail": "true",
                "thumbnail_mode": "frame",
                "ken_burns": "true",
                "skip_upload": "true",
                "upload_thumbnail": "false",
                "status": "pending",
                "started_at": "",
                "finished_at": "",
                "error": "",
                "output_path": "",
                "thumbnail_path": "",
            })
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(QUEUE_COLUMNS))
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="构建 VanishingTrades 选题库")
    parser.add_argument("--print-top", type=int, metavar="N", help="打印评分最高的 N 个职业")
    parser.add_argument(
        "--export-queue",
        metavar="PATH",
        help="导出兼容 episodes.csv 的 batch 队列",
    )
    parser.add_argument("--export-lang", choices=["zh", "en", "both"], default="zh")
    parser.add_argument("--export-top", type=int, default=20, help="导出前 N 个职业")
    args = parser.parse_args(argv)

    catalog = write_catalog()
    print(f"total_trades: {catalog['total_trades']}")
    print(f"catalog_path: {CATALOG_PATH.relative_to(REPO)}")

    if args.print_top:
        print_top(args.print_top, catalog)

    if args.export_queue:
        out = Path(args.export_queue)
        if not out.is_absolute():
            out = REPO / out
        export_queue(out, catalog, args.export_top, args.export_lang)
        print(f"exported_queue: {out.relative_to(REPO)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
