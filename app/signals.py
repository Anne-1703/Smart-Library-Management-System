from django.db.models.signals import post_save
from django.dispatch import receiver

from app.models import BorrowedBook, Fine, Notification, Payment


@receiver(post_save, sender=BorrowedBook)
def borrowed_book_notifications(sender, instance, created, **kwargs):
    if created:
        Notification.objects.create(
            user=instance.student,
            message=f"You have successfully borrowed '{instance.book.title}'. Due back on {instance.due_date.strftime('%d %b %Y')}.",
            notif_type=Notification.NotifType.GENERAL,
        )
    elif instance.status == BorrowedBook.Status.RETURNED:
        Notification.objects.create(
            user=instance.student,
            message=f"Thank you for returning '{instance.book.title}'.",
            notif_type=Notification.NotifType.RETURN_CONFIRM,
        )


@receiver(post_save, sender=Fine)
def fine_notifications(sender, instance, created, **kwargs):
    if created:
        Notification.objects.create(
            user=instance.student,
            message=f"A fine of Rs. {instance.amount} has been applied for '{instance.borrowed_book.book.title}'.",
            notif_type=Notification.NotifType.FINE,
        )


@receiver(post_save, sender=Payment)
def payment_notifications(sender, instance, created, **kwargs):
    if created:
        Notification.objects.create(
            user=instance.student,
            message=f"Payment of Rs. {instance.amount} received. Thank you!",
            notif_type=Notification.NotifType.FINE,
        )
