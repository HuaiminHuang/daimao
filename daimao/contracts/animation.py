"""Names and frame units shared by the player, exporters and review tools."""

from dataclasses import dataclass

FPS = 30
WORK_CYCLE = ("Working", "Working", "Groove")
SHOWS = {
    "Pet": "摸摸头",
    "Caught": "偷看被发现",
    "Wave": "挥爪",
    "Look": "追空气",
    "Listen": "侧耳听",
    "CupEar": "合爪侧听",
    "Hesitate": "光点去哪了",
    "Hush": "掩嘴偷笑",
    "Rub": "揉眼睛",
    "Wash": "舔爪洗脸",
    "FoxtailIdle": "举起狗尾巴草",
    "Peekaboo": "躲猫猫",
    "Foxtail": "摇狗尾巴草",
    "Nibble": "咬狗尾巴草",
    "Flutter": "追蝴蝶",
    "Toss": "双爪抛绣球",
    "Fumble": "漏接 · 追弹球",
    "ReachHop": "跳起够一够",
    "Row": "荷叶舟划水",
    "Duckling": "摸摸小黄鸭",
    "Harvest": "拔胡萝卜",
    "Bloom": "浇水等花开",
    "Walk": "原地踏步",
    "Side": "小跑 · 回头偷看",
    "Trail": "出猎 · 回头等你",
    "Boxer": "左右直拳",
    "FanStrike": "梅花扇连击",
    "Parasol": "旋伞格挡",
    "Dizzy": "晕头转向",
    "Potion": "仰头喝药",
    "Dance": "摇摆舞",
    "Shuffle": "碎步小跳",
    "Encore": "加演 · 唱跳谢幕",
    "Horn": "吹号听回声",
    "Drum": "太鼓加油",
    "Gong": "敲锣吓一跳",
    "Shades": "推墨镜",
    "Ten": "给你十分",
    "Clear": "击掌结算",
    "Photo": "赶上合照",
    "Bow": "鞠个躬",
    "DozePeek": "趴着探头",
    "Sleep": "打个盹",
}


@dataclass(frozen=True, slots=True)
class Frame:
    """A one-based frame number within a named clip."""

    clip: str
    number: int
