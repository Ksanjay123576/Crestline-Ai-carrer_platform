
from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import RegexValidator

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):

    password = serializers.CharField(
        write_only=True,
        min_length=8
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "password",
            "phone",
            "location"
        ]

    def validate_password(self, value):

        user = User(
            username=self.initial_data.get("username", ""),
            email=self.initial_data.get("email", "")
        )

        try:
            validate_password(value, user=user)

        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages)

        return value

    def create(self, validated_data):
        user = User.objects.create_user(**validated_data)
        return user


PHONE_VALIDATOR = RegexValidator(
    r"^\+?[0-9][0-9\s\-()]{6,14}$",
    "Enter a valid phone number.",
)


def clean_list(values):
    """Trim items and drop duplicates (ignoring case), keeping the order."""
    seen = set()
    cleaned = []

    for value in values:
        value = " ".join(value.split())

        if value and value.lower() not in seen:
            seen.add(value.lower())
            cleaned.append(value)

    return cleaned


def short_text_list():
    return serializers.ListField(
        child=serializers.CharField(max_length=60, allow_blank=False),
        max_length=5,
        required=False,
    )


class UserProfileSerializer(serializers.ModelSerializer):

    phone = serializers.CharField(
        max_length=15,
        required=False,
        allow_blank=True,
        validators=[PHONE_VALIDATOR],
    )

    target_roles = short_text_list()
    preferred_locations = short_text_list()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "location",
            "education",
            "experience_level",
            "target_roles",
            "preferred_locations",
            "created_at",
        ]
        read_only_fields = ["id", "username", "email", "created_at"]

    def validate_target_roles(self, value):
        return clean_list(value)

    def validate_preferred_locations(self, value):
        return clean_list(value)


class ChangePasswordSerializer(serializers.Serializer):

    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_current_password(self, value):
        user = self.context["request"].user

        if not user.check_password(value):
            raise serializers.ValidationError(
                "Your current password is incorrect."
            )

        return value

    def validate(self, attrs):
        user = self.context["request"].user

        if attrs["new_password"] == attrs["current_password"]:
            raise serializers.ValidationError({
                "new_password": [
                    "Your new password must be different from the current one."
                ]
            })

        try:
            validate_password(attrs["new_password"], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({
                "new_password": list(error.messages)
            }) from None

        return attrs
