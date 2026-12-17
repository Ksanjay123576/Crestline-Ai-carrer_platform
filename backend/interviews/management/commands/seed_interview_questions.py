from django.core.management.base import BaseCommand
from django.db import transaction

from interviews.models import InterviewQuestion
from interviews.question_bank import INTERVIEW_QUESTIONS


class Command(BaseCommand):
    help = (
        "Load or update the mock-interview question bank. Safe to run again: "
        "questions are updated in place and existing interview sessions are "
        "left untouched."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        created = 0
        updated = 0

        for item in INTERVIEW_QUESTIONS:
            _, was_created = InterviewQuestion.objects.update_or_create(
                question_text=item["question_text"],
                defaults={
                    "category": item["category"],
                    "skill": item["skill"],
                    "difficulty": item["difficulty"],
                    "is_active": True,
                },
            )

            if was_created:
                created += 1
            else:
                updated += 1

        total = InterviewQuestion.objects.filter(is_active=True).count()

        self.stdout.write(
            self.style.SUCCESS(
                f"{created} question(s) created, {updated} updated, "
                f"{total} questions available."
            )
        )
