"""Django REST Framework serializers for the news API."""

from rest_framework import serializers

from .models import (
    ApprovedArticleLog,
    Article,
    CustomUser,
    Newsletter,
    Publisher,
)


class UserSerializer(serializers.ModelSerializer):
    """Public representation of a user.

    Subscription fields are ``None`` for non-readers, and the journalist
    fields are ``None`` for non-journalists.
    """

    subscribed_publishers = serializers.SerializerMethodField()
    subscribed_journalists = serializers.SerializerMethodField()
    independent_articles = serializers.SerializerMethodField()
    newsletters = serializers.SerializerMethodField()

    class Meta:
        """Expose the public user fields as read-only."""

        model = CustomUser
        fields = [
            'id', 'username', 'first_name', 'last_name', 'role',
            'subscribed_publishers', 'subscribed_journalists',
            'independent_articles', 'newsletters',
        ]
        read_only_fields = fields

    @staticmethod
    def _ids(queryset):
        """Return a list of primary keys, or ``None`` for no queryset."""
        if queryset is None:
            return None
        return list(queryset.values_list('pk', flat=True))

    def get_subscribed_publishers(self, user):
        """Return the ids of the publishers a reader subscribes to."""
        subscriptions = user.reader_subscriptions
        return self._ids(subscriptions and subscriptions['publishers'])

    def get_subscribed_journalists(self, user):
        """Return the ids of the journalists a reader subscribes to."""
        subscriptions = user.reader_subscriptions
        return self._ids(subscriptions and subscriptions['journalists'])

    def get_independent_articles(self, user):
        """Return the ids of a journalist's approved independent articles."""
        articles = user.independent_articles
        if articles is not None:
            articles = articles.filter(approved=True)
        return self._ids(articles)

    def get_newsletters(self, user):
        """Return the ids of a journalist's newsletters."""
        return self._ids(user.independent_newsletters)


class PublisherSerializer(serializers.ModelSerializer):
    """Read-only representation of a publisher and its staff."""

    editors = serializers.StringRelatedField(many=True, read_only=True)
    journalists = serializers.StringRelatedField(many=True, read_only=True)

    class Meta:
        """Expose the publisher fields as read-only."""

        model = Publisher
        fields = [
            'id', 'name', 'description', 'owner', 'created_at',
            'editors', 'journalists',
        ]
        read_only_fields = fields


class ArticleSerializer(serializers.ModelSerializer):
    """Serializer for creating, updating and reading articles.

    ``author`` is always the authenticated journalist and ``approved``
    can only be changed through the dedicated approve endpoint.
    """

    author = serializers.PrimaryKeyRelatedField(read_only=True)
    author_name = serializers.CharField(source='author.__str__',
                                        read_only=True)
    publisher_name = serializers.CharField(source='publisher.name',
                                           read_only=True, default=None)

    class Meta:
        """Article fields; authorship and approval are read-only."""

        model = Article
        fields = [
            'id', 'title', 'content', 'author', 'author_name',
            'publisher', 'publisher_name', 'created_at', 'updated_at',
            'approved', 'approved_at',
        ]
        read_only_fields = [
            'author', 'created_at', 'updated_at', 'approved', 'approved_at',
        ]

    def validate_title(self, value):
        """Strip surrounding spaces and reject a blank title."""
        if not value.strip():
            raise serializers.ValidationError('The title cannot be blank.')
        return value.strip()

    def validate(self, attrs):
        """Check the author actually writes for the chosen publisher."""
        if self.instance is not None:
            author = self.instance.author
            publisher = attrs.get('publisher', self.instance.publisher)
        else:
            author = self.context['request'].user
            publisher = attrs.get('publisher')
        if publisher and not publisher.journalists.filter(
            pk=author.pk
        ).exists():
            raise serializers.ValidationError(
                {'publisher': 'The author does not write for this publisher.'}
            )
        return attrs


class NewsletterSerializer(serializers.ModelSerializer):
    """Serializer for newsletters; only approved articles may be added."""

    author = serializers.PrimaryKeyRelatedField(read_only=True)
    author_name = serializers.CharField(source='author.__str__',
                                        read_only=True)
    articles = serializers.PrimaryKeyRelatedField(
        many=True,
        required=False,
        queryset=Article.objects.filter(approved=True),
    )

    class Meta:
        """Newsletter fields; the author and date are read-only."""

        model = Newsletter
        fields = [
            'id', 'title', 'description', 'created_at',
            'author', 'author_name', 'articles',
        ]
        read_only_fields = ['author', 'created_at']


class ApprovedArticleLogSerializer(serializers.ModelSerializer):
    """Serializer for the ``/api/approved/`` log endpoint."""

    class Meta:
        """Log fields; only the article is supplied by the client."""

        model = ApprovedArticleLog
        fields = ['id', 'article', 'title', 'logged_by', 'logged_at']
        read_only_fields = ['title', 'logged_by', 'logged_at']

    def validate_article(self, article):
        """Reject articles that have not been approved."""
        if not article.approved:
            raise serializers.ValidationError(
                'Only approved articles can be logged.'
            )
        return article
