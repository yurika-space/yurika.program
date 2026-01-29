from datetime import timedelta
import decimal
from django.db.models import Q, F
from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.contrib.gis.db import models
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _
from django.utils.text import slugify
from django.utils import timezone
import uuid

ALLOWED_MODELS = ["event", "blog", "project", "projectfeature"]
ALLOWED_BOOKMARK_MODELS = ["event", "blog", "project"]

# Abstracts & Utilities


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class OwnableModel(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="%(class)s_owned",
    )

    class Meta:
        abstract = True


class SluggedModel(models.Model):
    slug = models.SlugField(unique=True, blank=True)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self.slug and hasattr(self, "title"):
            self.slug = slugify(self.title)
        elif not self.slug and hasattr(self, "name"):
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

class Organization(SluggedModel, TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    owners = models.ManyToManyField(settings.AUTH_USER_MODEL, through="OrgMembership")

class OrgMembership(models.Model):
    OWNER = 'OWNER'
    MANAGER = 'MANAGER'
    CONTRIBUTOR = 'CONTRIBUTOR'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    org = models.ForeignKey(Organization, on_delete=models.CASCADE)
    role = models.CharField(choices=[OWNER, MANAGER, CONTRIBUTOR])


# Tag System


class Tag(SluggedModel, TimeStampedModel):
    name = models.CharField(max_length=100)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="children",
    )
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="tags_created",
    )
    canonical = models.BooleanField(default=False)

    def __str__(self):
        return self.name


# Project Entity


class Project(OwnableModel, SluggedModel, TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner_user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    owner_org = models.ForeignKey(Organization, null=True, blank=True, on_delete=models.SET_NULL)

    domain = models.URLField(unique=True)
    is_verified = models.BooleanField(default=False)
    is_published = models.BooleanField(default=False)
    community_share_pct = models.DecimalField(max_digits=5, decimal_places=2)  # max 49
    is_community_owned = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(owner_user__isnull=False, owner_org__isnull=True) |
                          Q(owner_user__isnull=True, owner_org__isnull=False),
                name="project_owner_user_xor_owner_org",
                violation_error_message=_(
                    "Project must have either an owner user or an owner organization. Set one and leave the other blank."
                ),
            ),
            models.CheckConstraint(
                condition=Q(is_community_owned=True, community_share_pct=100) |
                            Q(is_community_owned=False, community_share_pct__lt=49, community_share_pct__gte=0),
                name='project_private_community_share_pct_limit',
                violation_error_message=_(
                    "Private projects must allocate less than 49% to community share, while community-owned projects must allocate 100%."
                ),
            ),
            models.CheckConstraint(
                condition=Q(is_published=False) | Q(is_verified=True),
                name="project_verified_before_published",
                violation_error_message=_(
                    "Project must be verified before it can be published."
                ),
            ),
        ]

    def __str__(self):
        return self.domain

    @property
    def available_community_shares(self) -> decimal.Decimal:
        """Calculate available community shares for investment.

        Returns:
            decimal.Decimal: Available community shares percentage.
        """
        invested_pct = sum(
            investment.share_pct for investment in self.investment_set.filter(exited_at__isnull=True)
        )
        return self.community_share_pct - invested_pct
    
class DomainVerification(TimeStampedModel):
    project = models.ForeignKey(Project, on_delete=models.CASCADE)
    token = models.CharField(max_length=255)
    verified_at = models.DateTimeField(null=True)
    
# Content

class BaseContent(OwnableModel, SluggedModel, TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255)
    description = models.TextField()
    published = models.BooleanField(default=False)
    allow_reviews = models.BooleanField(default=True)
    location = models.PointField(null=True, blank=True)
    tags = models.ManyToManyField(Tag, blank=True)
    project = models.ForeignKey(
        Project, null=True, blank=True, on_delete=models.SET_NULL
    )

    class Meta:
        abstract = True

class ProjectProfile(BaseContent):
    project = models.OneToOneField(
        Project, on_delete=models.CASCADE, related_name="profile"
    )
    contact_email = models.EmailField(blank=True)

    def __str__(self):
        return self.title
    
    @property
    def owner(self):
        return self.project.owner_user if self.project.owner_user else self.project.owner_org
    
    @property
    def website(self):
        return self.project.domain

class Event(BaseContent):
    name = models.CharField(max_length=255)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()

    recurring = models.BooleanField(default=False)

    RECUR_TYPE_CHOICES = [
        ('DAILY', _('Daily')),
        ('WEEKLY', _('Weekly')),
        ('FORTNIGHTLY', _('Every two weeks')),
        ('EVERY_3_WEEKS', _('Every three weeks')),
        ('MONTHLY', _('Monthly')),
    ]
    recurrence_type = models.CharField(
        max_length=10,
        choices=RECUR_TYPE_CHOICES,
        null=True,
        blank=True,
    )
    recurrence_ends_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Leave blank for indefinite recurrence")
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_at__gte=(F("starts_at") + timedelta(minutes=5)))
                & Q(ends_at__lte=(F("starts_at") + timedelta(days=1))),
                name="event_ends_at_gte_starts_at",
                violation_error_message=_(
                    "Event must last between 5 minutes and 1 day. Set recurring and recurrence type if this event occurs on more than one day."
                ),
            ),
            models.CheckConstraint(
                condition=Q(recurring=True, recurrence_type__isnull=False) |
                      Q(recurring=False, recurrence_type__isnull=True),
                name='event_recurrence_type_required_if_recurring',
                violation_error_message=_(
                    "Events can occur repeatedly only if you set both recurring and recurrence type"
                ),
            ),
        ]

    def __str__(self):
        return self.name


class ProjectFeature(BaseContent):
    content = models.TextField()
    funding_goal = models.DecimalField()
    allocated_funds = models.DecimalField(default=0)
    
    testing_links = models.JSONField(default=list, blank=True)
    analytics_access = models.JSONField(default=dict, blank=True)

    is_published = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)

    def __str__(self):
        return self.title


class Blog(BaseContent):
    content = models.TextField()

    def __str__(self):
        return self.title

class Comment(OwnableModel, TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    text = models.TextField()
    flagged = models.BooleanField(default=False)

    # Threading support
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.CASCADE, related_name="replies"
    )

    # Generic relation to content
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.UUIDField()
    content_object = GenericForeignKey("content_type", "object_id")

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(content_type__isnull=True),
                name="availability_occurrence_ends_at_gte_starts_at",
                violation_error_message=_(
                    "Availabilty occurrence must last at least two days. If you want an availability that does not recur, don't set any occurrence."
                ),
            ),
        ]

    def clean(self):
        if self.content_type.model not in ALLOWED_MODELS:
            raise ValidationError(
                _(f"Comments are not allowed on {self.content_type.model} objects."),
                code="comment_on_forbidden_model",
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class Review(OwnableModel, TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    text = models.TextField()
    rating = models.PositiveSmallIntegerField()
    flagged = models.BooleanField(default=False)

    # Generic relation to content
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.UUIDField()
    content_object = GenericForeignKey("content_type", "object_id")

    class Meta:
        ordering = ["created_at"]

    def clean(self):
        if self.content_type.model not in ALLOWED_MODELS:
            raise ValidationError(
                _(f"Reviews are not allowed on {self.content_type.model} objects."),
                code="review_on_forbidden_model",
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

class Bookmark(OwnableModel, TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # Generic relation to content
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.UUIDField()
    content_object = GenericForeignKey("content_type", "object_id")

    class Meta:
        ordering = ["created_at"]

    def clean(self):
        if self.content_type.model not in ALLOWED_BOOKMARK_MODELS:
            raise ValidationError(
                _(f"Bookmarks are not allowed on {self.content_type.model} objects."),
                code="bookmark_on_forbidden_model",
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

class List(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="lists"
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    is_public = models.BooleanField(default=False)
    is_unlisted = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.title} by {self.owner.username}"


class ListItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    list = models.ForeignKey(List, on_delete=models.CASCADE, related_name='items')
    bookmark = models.ForeignKey('Bookmark', on_delete=models.CASCADE, related_name='list_items')
    note = models.TextField(blank=True, help_text=_("Optional personal note for this bookmark in the list."))

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('list', 'bookmark')
        ordering = ['created_at']

    def __str__(self):
        return f"Bookmark in {self.list.title}"

# Investments
class Wallet(models.Model):
    KAIA = 'KAIA'
    SOLANA = 'SOLANA'
    BTC = 'BTC'
    ETH = 'ETH'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wallets")
    chain = models.CharField(choices=[KAIA, SOLANA, BTC, ETH])
    address = models.CharField(unique=True)
    is_primary = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True)
    
class Investment(models.Model, TimeStampedModel):
    donor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="investments")
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="investments")
    feature = models.ForeignKey(ProjectFeature, null=True, blank=True, on_delete=models.CASCADE, related_name="investments")

    amount = models.DecimalField(max_digits=10, decimal_places=2)
    share_pct = models.DecimalField(max_digits=5, decimal_places=2, editable=False)  # derived, immutable

    invested_at = models.DateTimeField(default=timezone.now, editable=False)
    exited_at = models.DateTimeField(null=True, blank=True, editable=False)

    def donor_share_value(self) -> decimal.Decimal:
        """Calculate current value of donor's share based on project valuation.

        Returns:
            decimal.Decimal: Current value of the donor's share.
        """
        # Placeholder logic; replace with actual valuation retrieval
        current_valuation = self.project.get_current_valuation()
        return (self.share_pct / decimal.Decimal(100)) * current_valuation
    
class Exit(TimeStampedModel):
    investment = models.OneToOneField(Investment, on_delete=models.CASCADE, related_name="exits")
    exit_value = models.DecimalField(max_digits=10, decimal_places=2)
    processed_at = models.DateTimeField(null=True)

class LedgerEntry(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, related_name="ledger_entries")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.CharField(max_length=255)
    tx_hash = models.CharField(max_length=255, null=True)

class Payout(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="payouts")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    scheduled_for = models.DateTimeField(null=True)
    processed_at = models.DateTimeField(null=True)