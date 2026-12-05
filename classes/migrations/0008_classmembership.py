from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def create_existing_memberships(apps, schema_editor):
    ClassModel = apps.get_model("classes", "ClassModel")
    ClassMembership = apps.get_model("classes", "ClassMembership")
    database = schema_editor.connection.alias
    member_rows = ClassModel.students.through.objects.using(database).values_list(
        "classmodel_id",
        "user_id",
    )
    owner_ids = dict(
        ClassModel.objects.using(database).values_list("pk", "owner_id")
    )
    ClassMembership.objects.using(database).bulk_create(
        [
            ClassMembership(
                class_model_id=class_id,
                user_id=user_id,
                role="admin" if owner_ids.get(class_id) == user_id else "student",
            )
            for class_id, user_id in member_rows
        ],
        ignore_conflicts=True,
    )


class Migration(migrations.Migration):

    dependencies = [
        ("classes", "0007_alter_classtask_is_test"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ClassMembership",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "role",
                    models.CharField(
                        choices=[("student", "Student"), ("admin", "Class admin")],
                        default="student",
                        max_length=10,
                    ),
                ),
                (
                    "class_model",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="memberships",
                        to="classes.classmodel",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="class_memberships",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
        ),
        migrations.AddConstraint(
            model_name="classmembership",
            constraint=models.UniqueConstraint(
                fields=("class_model", "user"),
                name="unique_class_membership",
            ),
        ),
        migrations.RunPython(create_existing_memberships, migrations.RunPython.noop),
    ]
