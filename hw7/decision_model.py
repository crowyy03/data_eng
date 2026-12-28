"""Вопросы к decision-модели в Ollama, нарезка описания и объединение ответов по частям."""
import os
import re
from dataclasses import dataclass

import requests

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
MODEL = os.environ.get("DECISION_MODEL", "d3:2b")
CHUNK_CHARS = 1200
OVERLAP_CHARS = 150

GRADE = {
    "type": "choice",
    "instructions": "Какой грейд у специалиста, которого ищет работодатель?",
    "criteria": {
        "junior": "Начинающий: без опыта или до 1 года, стажёр, младший специалист",
        "middle": "Самостоятельный специалист, опыт примерно 1-3 года",
        "senior": "Старший или ведущий специалист, опыт от 3 лет, сложные задачи, помогает другим",
        "lead": "Руководит командой: тимлид, руководитель группы или отдела",
    },
}
WORK_FORMAT = {
    "type": "choice",
    "instructions": "Какой формат работы указан в тексте вакансии?",
    "criteria": {
        "офис": "Нужно работать в офисе или на территории работодателя",
        "гибрид": "Часть времени в офисе, часть удалённо",
        "удалённо": "Можно работать полностью удалённо, из дома",
        "не указано": "В тексте ничего не сказано о месте работы",
    },
}


@dataclass
class Answer:
    grade: str
    work_format: str
    grade_probs: dict[str, float]
    format_parts: list[tuple[str, float]]


def split_text(text: str, limit: int = CHUNK_CHARS, overlap: int = OVERLAP_CHARS) -> list[str]:
    """Части до limit символов, по возможности до конца предложения. Соседние части перекрываются:
    иначе фразу "формат работы: офис" можно разрезать пополам, и её не увидит ни одна часть."""
    chunks, start = [], 0
    while len(text) - start > limit:
        window = text[start:start + limit]
        ends = [m.end() for m in re.finditer(r"[.!?;]\s", window)]
        cut = ends[-1] if ends and ends[-1] > limit * 2 // 3 else window.rfind(" ") + 1 or limit
        chunks.append(window[:cut].strip())
        start = text.find(" ", start + cut - overlap) + 1
    return chunks + [text[start:].strip()]


def ask(name: str, text: str, questions: dict[str, dict], model: str = MODEL) -> dict[str, dict]:
    response = requests.post(
        f"{OLLAMA_URL}/v1/systemone",
        json={"model": model, "state": f"Вакансия: {name}\n\n{text}", "questions": questions, "keep_alive": "30m"},
        timeout=300,
    )
    response.raise_for_status()
    return response.json()["answers"]


def merge_formats(parts: list[tuple[str, float]]) -> str:
    """Формат обычно назван в одной части текста, остальные отвечают "не указано".

    Гибрид или удалёнка хотя бы в одной части важнее офиса: "офис" часто следует из адреса или описания
    офиса. Если части спорят между собой, берётся более уверенный ответ.
    """
    for group in (("гибрид", "удалённо"), ("офис",)):
        found = [part for part in parts if part[0] in group]
        if found:
            return max(found, key=lambda part: part[1])[0]
    return "не указано"


def decide(name: str, description: str, model: str = MODEL, chunk: bool = True) -> Answer:
    texts = split_text(description) if chunk else [description]
    replies = [ask(name, text, {"grade": GRADE, "work_format": WORK_FORMAT}, model) for text in texts]

    grade_probs = {g: sum(r["grade"]["probabilities"][g] for r in replies) / len(replies) for g in GRADE["criteria"]}
    parts = [(r["work_format"]["choice"], r["work_format"]["probabilities"][r["work_format"]["choice"]]) for r in replies]
    return Answer(max(grade_probs, key=grade_probs.get), merge_formats(parts), grade_probs, parts)
