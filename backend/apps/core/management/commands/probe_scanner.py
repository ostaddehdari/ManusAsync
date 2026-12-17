"""Synthetic local scanner test; no user files, network services or writes."""
from django.core.management.base import BaseCommand, CommandError
from apps.artifacts.scanner import configured_scan

class Command(BaseCommand):
    help = "Check configured private scanner with inert bytes; optionally assert custom local test signature"
    def add_arguments(self, parser):
        parser.add_argument("--fixture-signature", action="store_true")
    def handle(self, *args, **options):
        verdict = configured_scan(b"ManusAsync ordinary inert probe")
        if verdict != "clean":
            raise CommandError("Scanner clean probe failed; retain quarantine")
        self.stdout.write("clean_probe=pass")
        if options["fixture_signature"]:
            verdict = configured_scan(b"MANUSASYNC_INERT_TEST_MARKER_2026")
            if verdict != "infected":
                raise CommandError("Inert fixture signature was not detected")
            self.stdout.write("fixture_detection=pass")
        self.stdout.write("operational_signature_freshness=not_verified")
