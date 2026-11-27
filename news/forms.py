"""Forms for the news website."""

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction

from .models import Article, CustomUser, Newsletter, Publisher


class RegistrationForm(UserCreationForm):
    """Sign-up form that lets a new user pick their role.

    Choosing the Publisher role also creates the publication the account
    will manage, so the publication name is required for that role.
    """

    publisher_name = forms.CharField(
        label='Publication name',
        max_length=150,
        required=False,
        help_text='Required when you sign up as a publisher.',
    )
    publisher_description = forms.CharField(
        label='About the publication',
        required=False,
        widget=forms.Textarea(attrs={'rows': 3}),
    )

    class Meta:
        """Build the form from the user model, including the role."""

        model = CustomUser
        fields = ['username', 'first_name', 'last_name', 'email', 'role']

    def clean_email(self):
        """Normalise the email address and reject duplicates.

        :raises django.forms.ValidationError: If another account already
            uses the address (compared case-insensitively).
        """
        email = self.cleaned_data['email'].strip().lower()
        if CustomUser.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                'An account with this email address already exists.'
            )
        return email

    def clean(self):
        """Require a unique publication name for publisher accounts."""
        cleaned_data = super().clean()
        if cleaned_data.get('role') != CustomUser.Role.PUBLISHER:
            return cleaned_data
        name = (cleaned_data.get('publisher_name') or '').strip()
        if not name:
            self.add_error(
                'publisher_name', 'Enter the name of your publication.'
            )
        elif Publisher.objects.filter(name__iexact=name).exists():
            self.add_error(
                'publisher_name',
                'A publication with this name already exists.',
            )
        cleaned_data['publisher_name'] = name
        return cleaned_data

    @transaction.atomic
    def save(self, commit=True):
        """Save the user and, for publishers, their publication."""
        user = super().save(commit=commit)
        if commit and user.is_publisher:
            Publisher.objects.create(
                owner=user,
                name=self.cleaned_data['publisher_name'],
                description=self.cleaned_data['publisher_description'],
            )
        return user


class PublisherForm(forms.ModelForm):
    """Let a publisher edit their publication and assign its staff."""

    class Meta:
        """Edit the publication details and its staff lists."""

        model = Publisher
        fields = ['name', 'description', 'editors', 'journalists']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'editors': forms.CheckboxSelectMultiple,
            'journalists': forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        """Limit the staff choices to active editors and journalists."""
        super().__init__(*args, **kwargs)
        Role = CustomUser.Role
        for field_name, role in (('editors', Role.EDITOR),
                                 ('journalists', Role.JOURNALIST)):
            self.fields[field_name].queryset = CustomUser.objects.filter(
                role=role, is_active=True
            ).order_by('username')
        self.fields['editors'].help_text = (
            'Editors who review articles for this publication.'
        )
        self.fields['journalists'].help_text = (
            'Journalists who may publish articles under this publication.'
        )

    def clean_name(self):
        """Strip surrounding spaces and reject a blank name."""
        name = self.cleaned_data['name'].strip()
        if not name:
            raise forms.ValidationError('The name cannot be blank.')
        return name


class ArticleForm(forms.ModelForm):
    """Create or edit an article.

    Journalists may only choose a publisher they write for; leaving the
    publisher empty publishes the article independently.
    """

    class Meta:
        """Expose the title, content and optional publisher."""

        model = Article
        fields = ['title', 'content', 'publisher']
        widgets = {'content': forms.Textarea(attrs={'rows': 12})}

    def __init__(self, *args, author, **kwargs):
        """Bind the form to its author.

        :param author: The journalist writing the article. Only the
            publishers this journalist writes for are offered.
        """
        super().__init__(*args, **kwargs)
        self.instance.author = author
        self.fields['publisher'].queryset = Publisher.objects.filter(
            journalists=author
        )
        self.fields['publisher'].empty_label = 'Independent (no publisher)'

    def clean_title(self):
        """Strip surrounding spaces and reject a blank title."""
        title = self.cleaned_data['title'].strip()
        if not title:
            raise forms.ValidationError('The title cannot be blank.')
        return title


class NewsletterForm(forms.ModelForm):
    """Create or edit a newsletter made of approved articles."""

    class Meta:
        """Expose the title, description and article selection."""

        model = Newsletter
        fields = ['title', 'description', 'articles']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'articles': forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        """Offer only approved articles for inclusion."""
        super().__init__(*args, **kwargs)
        self.fields['articles'].queryset = Article.objects.filter(
            approved=True
        )
