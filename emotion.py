"""Compile a marked-up line into speech chunks and exact silence intervals."""

import re
from dataclasses import dataclass

# Speed, semitones and relative gap at 60% for clones, direction for built-ins.
STYLES = {
    "自然": (1, 0, 1, ""),
    "愉快": (1.06, 1, 0.85, "带着笑意，轻快愉悦"),
    "温柔": (0.94, 0.35, 1.22, "轻柔温暖地说，像在安慰朋友"),
    "平静": (0.96, -0.3, 1.15, "平静松弛地讲述"),
    "严肃": (0.95, -0.8, 1.2, "严肃认真、沉稳有力"),
    "低落": (0.88, -1.2, 1.35, "低落、伤感，声音放轻"),
    "疑问": (1, 0.65, 1.1, "好奇地发问，句尾自然上扬"),
    "自嘲": (0.98, -0.35, 1.25, "略带无奈地自嘲，带一点笑意"),
    "愤怒": (1.08, 0.7, 0.75, "愤怒地质问，咬紧字头，重读关键词，句尾短促有力"),
    "兴奋": (1.12, 1.5, 0.7, "兴奋地分享好消息，语调跳跃上扬，节奏明快，带着笑意"),
    "激昂": (
        1.07,
        1,
        0.88,
        "像在台上鼓舞人群，声音坚定开阔，重音层层推进，结尾铿锵有力",
    ),
    "冷漠": (0.93, -1.2, 1.22, "语气冰冷疏离，音调低而平，吐字干脆，句尾收住"),
    "暴怒": (1.15, 1.35, 0.62, "怒火爆发，近乎怒吼，强烈重读，短句有爆发力"),
    "悲伤": (0.88, -0.9, 1.4, "悲伤沉重，气息不稳，尾音逐渐低落"),
    "恐惧": (1.09, 1.35, 0.76, "害怕得声音发颤，呼吸急促，语气紧张"),
    "嘲讽": (0.96, 0.45, 1.15, "略带不屑地反问，拖长重音，尾音挑起"),
    "震惊": (1.05, 1.6, 1.16, "难以置信，突然扬起声调，带着惊愕停顿"),
    "无奈": (0.93, -0.6, 1.2, "像叹气一样说话，疲惫地放低尾音"),
    "低语": (0.91, -0.75, 1.1, "贴近耳边轻声说，气声清晰，放慢语速"),
    "旁白": (0.96, -0.35, 1.12, "以沉稳清晰的纪录片旁白口吻叙述，节奏从容"),
    "失望": (0.9, -0.8, 1.25, "失望地说，声音逐渐变轻，句尾下沉"),
    "哽咽": (0.86, 0.4, 1.5, "强忍泪水，嗓音哽咽，断续带着颤音"),
    "冷笑": (0.94, -0.45, 1.15, "带着轻蔑的冷笑，语气疏离，短促收尾"),
}


@dataclass(frozen=True)
class Chunk:
    text: str
    style: str
    strength: int
    before: int  # milliseconds of silence, inserted after speed adjustment

    def direction(self):
        cue = STYLES[self.style][3] if self.style in STYLES else self.style
        if not cue or not self.strength:
            return None
        level = (
            "轻微流露，保持克制",
            "有所流露，语气自然",
            "清晰表现情绪",
            "强烈表现情绪，突出语气变化",
            "情绪达到极致，充分投入表演",
        )[(self.strength - 1) // 20]
        return f"{level}（强度{self.strength}/100）。{cue}"

    def effects(self):
        speed, pitch, gap, _ = STYLES[self.style]
        scale = self.strength / 60
        return 1 + (speed - 1) * scale, pitch * scale, 1 + (gap - 1) * scale


def split(text):
    for line in text.splitlines():
        line = line.strip()
        while line:
            end = min(29, len(line))
            if end < len(line):
                stops = [
                    i + 1
                    for i, c in enumerate(line[:end])
                    if c in "，。？！；…、,.!?;： " and i >= 8
                ]
                if stops:
                    end = stops[-1]
            piece, line = line[:end].strip(), line[end:].strip()
            if re.search(r"\w", piece):
                yield piece


def compile_line(row, builtin, pause):
    base = row.get("strength", 60)
    if type(base) is not int or not 0 <= base <= 100:
        raise ValueError("情感强度须为 0–100 的整数")
    style, strength = row["style"], base
    chunks, pending, newline = [], None, False
    source = row["text"].replace("【", "[").replace("】", "]")
    for index, part in enumerate(re.split(r"(\[[^\[\]\r\n]*\])", source)):
        if index % 2:
            key, sep, value = part[1:-1].replace("：", ":").partition(":")
            key, value = key.strip(), value.strip()
            if key == "停顿":
                match = re.fullmatch(r"([0-9]{1,2}(?:\.[0-9]{1,3})?)\s*秒?", value)
                if not match or float(match[1]) > 15:
                    raise ValueError("停顿范围 0–15 秒，例如 [停顿:0.5秒]")
                pending = (pending or 0) + round(float(match[1]) * 1000)
            elif key == "情感":
                if not builtin:
                    raise ValueError(
                        "自定义情感描述仅适用于内置角色，克隆声线请用 [愤怒:90] 等预设"
                    )
                if not 1 <= len(value) <= 120 or not re.search(r"\w", value):
                    raise ValueError("请填写 1–120 字的情感描述")
                style, strength = value, base
            elif key == "默认" and not sep:
                style, strength = row["style"], base
            elif key in STYLES:
                if sep and (not re.fullmatch("[0-9]{1,3}", value) or int(value) > 100):
                    raise ValueError("标签强度须为 0–100 的整数，例如 [激昂:90]")
                style, strength = key, int(value) if sep else base
            else:
                raise ValueError(f"未知标签 {part[:32]}，请使用情感预设或停顿")
            continue
        if "[" in part or "]" in part:
            raise ValueError("请检查标签括号，标签不能嵌套或跨行")
        for i, line in enumerate(part.split("\n")):
            if i:
                newline = True
            for j, text in enumerate(split(line)):
                gap = pending
                if gap is None:
                    ratio = (
                        1
                        if builtin
                        or row.get("model") in ("index", "fish")
                        or not chunks
                        else chunks[-1].effects()[2]
                    )
                    gap = round(pause * ratio) if chunks and (newline or j) else 0
                chunks.append(Chunk(text, style, strength, gap))
                pending, newline = None, False
    if not chunks:
        raise ValueError("标签之外还需要有可朗读的台词")
    return chunks, pending or 0


def compile_script(config, builtins):
    count = silence = 0
    for i, row in enumerate(config["lines"], 1):
        try:
            chunks, tail = compile_line(row, row["voice"] in builtins, config["pause"])
        except ValueError as e:
            raise ValueError(f"第 {i} 条台词 · {e}") from None
        count += len(chunks)
        silence += tail + sum(c.before for c in chunks)
        if count > 150:
            raise ValueError("超过 150 个语音片段，请分批合成")
        if silence > 900000:
            raise ValueError("总停顿超过 15 分钟，请分批合成")
        yield chunks, tail
