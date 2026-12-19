from django.contrib import admin

from .models import LearningPath, LearningProgress, LearningTopic, PathEnrollment


@admin.register(LearningPath)
class LearningPathAdmin(admin.ModelAdmin):
    list_display = ("title", "slug", "level", "order", "estimated_hours", "topic_count")
    list_filter = ("level",)
    search_fields = ("title", "slug", "description")

    @admin.display(description="Topics")
    def topic_count(self, obj):
        return obj.topics.count()


@admin.register(LearningTopic)
class LearningTopicAdmin(admin.ModelAdmin):
    list_display = ("title", "path", "slug", "order", "practice_tag")
    list_filter = ("path",)
    search_fields = ("title", "slug", "summary", "practice_tag")


@admin.register(PathEnrollment)
class PathEnrollmentAdmin(admin.ModelAdmin):
    list_display = ("user", "path", "status", "started_at", "updated_at")
    list_filter = ("status", "path")
    search_fields = ("user__email", "user__username", "path__title")


@admin.register(LearningProgress)
class LearningProgressAdmin(admin.ModelAdmin):
    list_display = ("user", "topic", "state", "checkpoint_passed", "practice_solved", "updated_at")
    list_filter = ("state", "checkpoint_passed")
    search_fields = ("user__email", "topic__title")
