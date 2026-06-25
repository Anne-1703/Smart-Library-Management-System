from app.models import Notification


def site_globals(request):
    context = {
        "SITE_NAME": "Smart Library",
    }
    if request.user.is_authenticated:
        context["unread_notifications_count"] = Notification.objects.filter(
            user=request.user, is_read=False
        ).count()
    return context
