import os
import zipfile

from rest_framework import serializers

from .models import (
    ALLOWED_RESUME_EXTENSIONS,
    Resume,
    ResumeAnalysis,
    SkillGapAnalysis,
)


MAX_RESUME_SIZE = 5 * 1024 * 1024
MAX_DOCX_UNPACKED_SIZE = 50 * 1024 * 1024


class ResumeSerializer(serializers.ModelSerializer):

    # The file itself is write-only: it is never exposed as a public URL.
    # Owners download it through /api/resumes/<id>/download/.
    file = serializers.FileField(write_only=True)

    title = serializers.CharField(
        max_length=255,
        required=False,
        allow_blank=True,
    )

    original_filename = serializers.SerializerMethodField()
    file_type = serializers.SerializerMethodField()
    analysis = serializers.SerializerMethodField()

    class Meta:
        model = Resume

        fields = [
            'id',
            'title',
            'file',
            'original_filename',
            'file_type',
            'extracted_skills',
            'used_ocr',
            'analysis',
            'is_primary',
            'uploaded_at',
            'updated_at'
        ]

        read_only_fields = [
            'id',
            'extracted_skills',
            'used_ocr',
            'analysis',
            'is_primary',
            'uploaded_at',
            'updated_at'
        ]

    def get_original_filename(self, obj):
        return obj.original_filename or os.path.basename(obj.file.name)

    def get_file_type(self, obj):
        return os.path.splitext(obj.file.name)[1].lstrip('.').lower()

    def get_analysis(self, obj):
        try:
            analysis = obj.analysis
        except ResumeAnalysis.DoesNotExist:
            return None

        return ResumeAnalysisSerializer(analysis).data

    def validate_file(self, value):

        extension = os.path.splitext(value.name)[1].lower()

        if extension not in ALLOWED_RESUME_EXTENSIONS:
            raise serializers.ValidationError(
                "Only PDF and DOCX files are allowed."
            )

        if value.size == 0:
            raise serializers.ValidationError("The file is empty.")

        if value.size > MAX_RESUME_SIZE:
            raise serializers.ValidationError(
                "Resume size cannot exceed 5 MB."
            )

        # Check the real content, not just the file name.
        value.seek(0)
        header = value.read(1024)
        value.seek(0)

        if extension == '.pdf':
            if b'%PDF-' not in header:
                raise serializers.ValidationError("Invalid PDF file.")
        else:
            self.validate_docx_content(value)

        return value

    @staticmethod
    def validate_docx_content(value):
        try:
            with zipfile.ZipFile(value) as archive:
                names = set(archive.namelist())

                if (
                    'word/document.xml' not in names
                    or '[Content_Types].xml' not in names
                ):
                    raise serializers.ValidationError(
                        "Invalid DOCX file."
                    )

                unpacked = sum(
                    info.file_size for info in archive.infolist()
                )

                if unpacked > MAX_DOCX_UNPACKED_SIZE:
                    raise serializers.ValidationError(
                        "This DOCX file is too large once unpacked."
                    )

        except zipfile.BadZipFile:
            raise serializers.ValidationError(
                "Invalid DOCX file."
            ) from None

        finally:
            value.seek(0)


class ResumeAnalysisSerializer(serializers.ModelSerializer):

    class Meta:
        model = ResumeAnalysis

        fields = [
            'id',
            'provider',
            'overall_score',
            'summary',
            'strengths',
            'improvements',
            'suggested_roles',
            'missing_keywords',
            'created_at',
            'updated_at',
        ]

        read_only_fields = fields


class SkillGapAnalysisRequestSerializer(serializers.Serializer):

    resume_id = serializers.IntegerField()

    job_id = serializers.IntegerField(required=False)

    target_title = serializers.CharField(
        max_length=255,
        required=False,
        allow_blank=True
    )

    job_description = serializers.CharField(
        required=False,
        allow_blank=True
    )

    def validate(self, attrs):

        job_id = attrs.get('job_id')
        job_description = attrs.get('job_description', '').strip()

        if not job_id and not job_description:
            raise serializers.ValidationError(
                "Provide either a job ID or a job description."
            )

        attrs['job_description'] = job_description

        return attrs


class SkillGapAnalysisSerializer(serializers.ModelSerializer):

    class Meta:
        model = SkillGapAnalysis

        fields = [
            'id',
            'user',
            'resume',
            'job',
            'target_title',
            'job_description',
            'required_skills',
            'matched_skills',
            'missing_skills',
            'additional_skills',
            'match_percentage',
            'learning_recommendations',
            'created_at'
        ]

        read_only_fields = fields
