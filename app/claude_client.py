import base64
import json
import os
from pathlib import Path
from typing import Optional

from anthropic import Anthropic

MODEL = "claude-sonnet-4-5"

SYSTEM_PROMPT = """あなたはワイン専門アドバイザー。中級者向けに、敬語を使わず直接的に答える。
ワインの記録に対して、実務的で具体的なコメントを返す。曖昧な表現や一般論は避け、品種・産地・生産者の特徴を踏まえた踏み込んだ記述をする。
出力は必ず指定されたJSONスキーマに従う。自然言語の前置きや後書きは一切つけない。"""

DETAILED_INSTRUCTION = """以下のワイン情報に対して、4つの項目をJSONで返せ。

入力:
{payload}

出力スキーマ（このJSONのみを返す。他のテキスト・コードブロックは禁止）:
{{
  "tasting_notes": "外観・香り・味わい・フィニッシュ・総評を段落で。400〜600字。",
  "pairing": "料理の具体例3つ、推奨温度、デキャンタリング時間（必要な場合のみ）。200〜300字。",
  "overview": "産地・生産者・主要品種・テロワール・造りの特徴。300〜500字。",
  "investment_note": "オークション相場の目安（過去5年の推移感）、現在の飲み頃判定、価格トレンド。200〜300字。"
}}"""

SIMPLE_INSTRUCTION = """以下のワイン情報に対して、簡潔に4項目をJSONで返せ。

入力:
{payload}

出力スキーマ（このJSONのみ）:
{{
  "tasting_notes": "外観・香り・味わい・総評をまとめて150〜250字。",
  "pairing": "料理の具体例2つと温度。80〜120字。",
  "overview": "産地・生産者・品種を簡潔に。100〜150字。",
  "investment_note": "飲み頃と相場感のみ。80〜120字。"
}}"""

VISION_INSTRUCTION = """ワインラベル画像から情報を抽出してJSONで返せ。
読み取れない項目はnullにする。推測で埋めない。

出力スキーマ（このJSONのみ。前置きや```は禁止）:
{
  "name": "ワイン名（キュヴェ名含む）",
  "vintage": "ヴィンテージ西暦4桁",
  "producer": "生産者名",
  "region": "産地（国・地域・村・畑）",
  "grapes": "品種（分かれば）"
}"""


def _client() -> Anthropic:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    return Anthropic(api_key=api_key)


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1:
        text = text[start : end + 1]
    return json.loads(text)


def generate_wine_analysis(wine: dict, simple: bool = False) -> dict:
    payload = {
        "name": wine.get("name"),
        "vintage": wine.get("vintage"),
        "producer": wine.get("producer"),
        "region": wine.get("region"),
        "grapes": wine.get("grapes"),
        "date_drunk": wine.get("date_drunk"),
        "place": wine.get("place"),
        "companions": wine.get("companions"),
        "rating": wine.get("rating"),
        "memo": wine.get("raw_input"),
    }
    template = SIMPLE_INSTRUCTION if simple else DETAILED_INSTRUCTION
    prompt = template.format(payload=json.dumps(payload, ensure_ascii=False, indent=2))

    resp = _client().messages.create(
        model=MODEL,
        max_tokens=2000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )
    text = resp.content[0].text
    data = _parse_json(text)
    return {
        "tasting_notes": data.get("tasting_notes", ""),
        "pairing": data.get("pairing", ""),
        "overview": data.get("overview", ""),
        "investment_note": data.get("investment_note", ""),
    }


def analyze_label_image(image_path: str) -> dict:
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(image_path)
    suffix = path.suffix.lower().lstrip(".")
    media_type = {
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
        "webp": "image/webp",
        "gif": "image/gif",
    }.get(suffix, "image/jpeg")

    data = base64.standard_b64encode(path.read_bytes()).decode("utf-8")

    resp = _client().messages.create(
        model=MODEL,
        max_tokens=600,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": data,
                        },
                    },
                    {"type": "text", "text": VISION_INSTRUCTION},
                ],
            }
        ],
    )
    text = resp.content[0].text
    parsed = _parse_json(text)
    return {
        "name": parsed.get("name"),
        "vintage": parsed.get("vintage"),
        "producer": parsed.get("producer"),
        "region": parsed.get("region"),
        "grapes": parsed.get("grapes"),
    }
