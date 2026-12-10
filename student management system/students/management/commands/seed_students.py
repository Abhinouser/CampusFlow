from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from students.models import Student


class Command(BaseCommand):
    help = "Create sample students for the local dashboard."

    def handle(self, *args, **options):
        samples = [
            ("Maya", "Chen", "maya.chen@example.edu", "Computer Science", 3, "active", "3.82", "Software developer and student mentor. Loves building accessible apps and leading the coding club."),
            ("Jordan", "Rivera", "jordan.rivera@example.edu", "Business & Management", 2, "active", "3.67", "Creative entrepreneur interested in marketing, community leadership, and sustainable business."),
            ("Aisha", "Patel", "aisha.patel@example.edu", "Mechanical Engineering", 4, "active", "3.91", "Engineering researcher, robotics team captain, and peer mentor with a passion for product design."),
            ("Noah", "Williams", "noah.williams@example.edu", "Visual Arts & Design", 2, "active", "3.74", "Visual artist and designer who enjoys collaborative projects, illustration, and creative writing."),
            ("Sofia", "Garcia", "sofia.garcia@example.edu", "Biological Sciences", 3, "active", "3.58", "Biology student pursuing lab research and environmental science. Volunteer tutor for first year students."),
            ("Ethan", "Brooks", "ethan.brooks@example.edu", "Computer Science", 1, "active", "3.31", "Curious beginner learning Python and web development. Interested in joining a study group and finding a mentor."),
            ("Priya", "Shah", "priya.shah@example.edu", "Business & Management", 4, "graduated", "3.88", "Honors graduate and former student association president. Scholarship recipient and community volunteer."),
            ("Leo", "Martin", "leo.martin@example.edu", "Mechanical Engineering", 2, "inactive", "2.61", "Taking time away from campus. Previously participated in the engineering design lab and football team."),
        ]
        created = 0
        today = timezone.localdate()
        for index, (first, last, email, course, year, status, gpa, bio) in enumerate(samples):
            _, was_created = Student.objects.get_or_create(email=email, defaults={
                "first_name": first, "last_name": last, "course": course, "year": year,
                "status": status, "gpa": gpa, "bio": bio,
                "enrolled_on": today - timedelta(days=80 + index * 63),
            })
            created += was_created
        self.stdout.write(self.style.SUCCESS(f"Added {created} sample students ({len(samples) - created} already existed)."))
