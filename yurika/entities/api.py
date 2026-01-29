from rest_framework import serializers, viewsets, permissions
from rest_framework.routers import DefaultRouter
from django.contrib.contenttypes.models import ContentType

from .models import (
    Project, Event, Service,
    AidNeed, AidOffer, Blog,
    Review, Comment, Bookmark,
    List, ListItem, Tag
)


# ----- 🔐 Permissions -----
class IsOwnerOrReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return hasattr(obj, 'owner') and obj.owner == request.user


# ----- 📦 Serializers -----
class ProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = '__all__'


class EventSerializer(serializers.ModelSerializer):
    class Meta:
        model = Event
        fields = '__all__'


class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = '__all__'


class AidNeedSerializer(serializers.ModelSerializer):
    class Meta:
        model = AidNeed
        fields = '__all__'


class AidOfferSerializer(serializers.ModelSerializer):
    class Meta:
        model = AidOffer
        fields = '__all__'


class BlogSerializer(serializers.ModelSerializer):
    class Meta:
        model = Blog
        fields = '__all__'


class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = '__all__'


class CommentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = '__all__'


class BookmarkSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bookmark
        fields = '__all__'


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = '__all__'


class ListSerializer(serializers.ModelSerializer):
    class Meta:
        model = List
        fields = '__all__'


class ListItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ListItem
        fields = '__all__'


# ----- 📡 ViewSets -----
class ProjectViewSet(viewsets.ModelViewSet):
    queryset = Project.objects.all()
    serializer_class = ProjectSerializer
    permission_classes = [IsOwnerOrReadOnly]


class EventViewSet(viewsets.ModelViewSet):
    queryset = Event.objects.all()
    serializer_class = EventSerializer
    permission_classes = [IsOwnerOrReadOnly]


class ServiceViewSet(viewsets.ModelViewSet):
    queryset = Service.objects.all()
    serializer_class = ServiceSerializer
    permission_classes = [IsOwnerOrReadOnly]


class AidNeedViewSet(viewsets.ModelViewSet):
    queryset = AidNeed.objects.all()
    serializer_class = AidNeedSerializer
    permission_classes = [IsOwnerOrReadOnly]


class AidOfferViewSet(viewsets.ModelViewSet):
    queryset = AidOffer.objects.all()
    serializer_class = AidOfferSerializer
    permission_classes = [IsOwnerOrReadOnly]


class BlogViewSet(viewsets.ModelViewSet):
    queryset = Blog.objects.all()
    serializer_class = BlogSerializer
    permission_classes = [IsOwnerOrReadOnly]


class ReviewViewSet(viewsets.ModelViewSet):
    queryset = Review.objects.all()
    serializer_class = ReviewSerializer
    permission_classes = [IsOwnerOrReadOnly]


class CommentViewSet(viewsets.ModelViewSet):
    queryset = Comment.objects.all()
    serializer_class = CommentSerializer
    permission_classes = [IsOwnerOrReadOnly]


class BookmarkViewSet(viewsets.ModelViewSet):
    queryset = Bookmark.objects.all()
    serializer_class = BookmarkSerializer
    permission_classes = [permissions.IsAuthenticated]


class TagViewSet(viewsets.ModelViewSet):
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]


class ListViewSet(viewsets.ModelViewSet):
    queryset = List.objects.all()
    serializer_class = ListSerializer
    permission_classes = [IsOwnerOrReadOnly]


class ListItemViewSet(viewsets.ModelViewSet):
    queryset = ListItem.objects.all()
    serializer_class = ListItemSerializer
    permission_classes = [IsOwnerOrReadOnly]


# ----- 🔀 Router Registration -----
router = DefaultRouter()
router.register(r'projects', ProjectViewSet)
router.register(r'events', EventViewSet)
router.register(r'services', ServiceViewSet)
router.register(r'aid-needs', AidNeedViewSet)
router.register(r'aid-offers', AidOfferViewSet)
router.register(r'blogs', BlogViewSet)
router.register(r'reviews', ReviewViewSet)
router.register(r'comments', CommentViewSet)
router.register(r'bookmarks', BookmarkViewSet)
router.register(r'tags', TagViewSet)
router.register(r'lists', ListViewSet)
router.register(r'list-items', ListItemViewSet)

# To use in your urls.py:
# from .api import router as api_router
# urlpatterns = [
#     path('api/', include(api_router.urls)),
# ]
