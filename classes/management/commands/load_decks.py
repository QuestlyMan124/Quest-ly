import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from classes.models import Deck, Question


class Command(BaseCommand):
    help = "Loads quiz and flashcard decks from JSON files in decks_data/"

    def handle(self, *args, **options):
        data_dir = Path(settings.BASE_DIR) / "decks_data"
        if not data_dir.is_dir():
            raise CommandError(f"Folder '{data_dir}' not found.")

        files = sorted(data_dir.glob("*.json"))
        if not files:
            raise CommandError(f"No JSON deck files found in '{data_dir}'.")

        for file_path in files:
            try:
                payload = json.loads(file_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise CommandError(f"{file_path.name}: invalid JSON: {exc}") from exc

            if not isinstance(payload, dict) or not payload.get("title"):
                raise CommandError(f"{file_path.name}: expected a deck object with a title.")
            if not isinstance(payload.get("questions", []), list):
                raise CommandError(f"{file_path.name}: 'questions' must be a list.")

            questions = []
            for index, item in enumerate(payload.get("questions", []), start=1):
                if not isinstance(item, dict):
                    raise CommandError(
                        f"{file_path.name}: question {index} must be an object."
                    )
                question = item.get("question")
                choices = item.get("choices")
                answer = item.get("answer")
                if (
                    not isinstance(question, str)
                    or not question.strip()
                    or not isinstance(choices, list)
                    or len(choices) < 2
                    or not all(isinstance(choice, str) for choice in choices)
                    or not isinstance(answer, str)
                    or answer not in choices
                ):
                    raise CommandError(
                        f"{file_path.name}: question {index} needs a question, "
                        "at least two string choices, and an answer included in choices."
                    )
                questions.append(
                    Question(
                        question=question,
                        choices=choices,
                        answer=answer,
                        hint=item.get("hint", ""),
                        order=index - 1,
                    )
                )

            with transaction.atomic():
                deck, created = Deck.objects.update_or_create(
                    title=payload["title"],
                    defaults={
                        "subject": payload.get("subject", "General"),
                        "grade_level": payload.get("grade_level", "5th Grade"),
                        "audience": payload.get("audience", "student"),
                    },
                )
                deck.questions.all().delete()
                for question in questions:
                    question.deck = deck
                Question.objects.bulk_create(questions)

            action = "Created" if created else "Updated"
            self.stdout.write(self.style.SUCCESS(f"{action}: {deck.title}"))
