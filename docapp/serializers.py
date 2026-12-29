from rest_framework import serializers
from .models import Document, DocumentType, SigningToken, DocumentSigner


class DocumentSignerSerializer(serializers.ModelSerializer):
    """Сериализатор подписавшего"""

    full_name = serializers.SerializerMethodField()
    email = serializers.SerializerMethodField()

    def get_full_name(self, obj):
        if obj.user:
            return obj.user.get_full_name()
        return obj.employee.full_name if obj.employee else ""

    def get_email(self, obj):
        if obj.user:
            return obj.user.email
        return obj.employee.email if obj.employee else ""

    class Meta:
        model = DocumentSigner
        fields = [
            "id",
            "user",
            "full_name",
            "email",
            "role",
            "signed_at",
            "signature_data",
            "certificate_serial",
        ]
        read_only_fields = ["signed_at", "certificate_serial"]


class DocumentCreateSerializer(serializers.Serializer):
    """Сериализатор для создания документа"""

    device_serial = serializers.CharField(required=True)
    doc_type = serializers.ChoiceField(
        choices=DocumentType.choices, required=True)
    note = serializers.CharField(required=False, allow_blank=True)
    manual = serializers.BooleanField(required=False, default=False)
    target_arm = serializers.CharField(required=False, allow_blank=True, allow_null=True)


class DocumentListSerializer(serializers.ModelSerializer):
    """Краткий список документов"""

    device_name = serializers.CharField(source="device.name", read_only=True)
    doc_type_display = serializers.CharField(source="get_doc_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    serial_number = serializers.CharField(
        source="device.serial_number", read_only=True)
    inventory_number = serializers.CharField(
        source="device.inventory_number", read_only=True
    )
    mol_name = serializers.CharField(
        source="device.mol.get_full_name", read_only=True, allow_null=True
    )
    assigned_to_name = serializers.CharField(
        source="device.assigned_to.get_full_name", read_only=True, allow_null=True
    )
    device_status = serializers.CharField(
        source="device.status", read_only=True)

    class Meta:
        model = Document
        fields = [
            "id",
            "device",
            "device_name",
            "serial_number",
            "inventory_number",
            "doc_type",
            "doc_type_display",
            "status",
            "status_display",
            "created_at",
            "created_by",
            "mol_name",
            "assigned_to_name",
            "device_status",
            "scan",
        ]
        read_only_fields = ["created_at", "created_by"]


class DocumentDetailSerializer(serializers.ModelSerializer):
    """Полный документ с подписантами"""

    device_name = serializers.CharField(source="device.name", read_only=True)
    serial_number = serializers.CharField(
        source="device.serial_number", read_only=True)
    inventory_number = serializers.CharField(
        source="device.inventory_number", read_only=True
    )
    mol_name = serializers.CharField(
        source="device.mol.get_full_name", read_only=True, allow_null=True
    )
    mol_email = serializers.CharField(
        source="device.mol.email", read_only=True, allow_null=True
    )
    assigned_to_name = serializers.CharField(
        source="device.assigned_to.get_full_name", read_only=True, allow_null=True
    )
    assigned_to_email = serializers.CharField(
        source="device.assigned_to.email", read_only=True, allow_null=True
    )
    device_status = serializers.CharField(
        source="device.status", read_only=True)
    signers = DocumentSignerSerializer(many=True, read_only=True)

    class Meta:
        model = Document
        fields = [
            "id",
            "device",
            "device_name",
            "serial_number",
            "inventory_number",
            "doc_type",
            "status",
            "created_at",
            "created_by",
            "mol_name",
            "mol_email",
            "assigned_to_name",
            "assigned_to_email",
            "device_status",
            "signers",
            "scan",
            "manual_signed_at",
            "cancel_reason",
        ]
        read_only_fields = ["created_at", "created_by"]


class SigningTokenSerializer(serializers.ModelSerializer):
    """Сериализатор токена подписания"""

    class Meta:
        model = SigningToken
        fields = ["token", "role", "created_at", "expires_at", "used"]


class DocumentSignSerializer(serializers.Serializer):
    """Сериализатор для подписания"""

    token = serializers.CharField(required=False)
    certificate_serial = serializers.CharField(
        required=False, allow_blank=True)
    signature_data = serializers.CharField(required=False, allow_blank=True)

    def validate(self, data):
        token = data.get("token")
        cert_serial = data.get("certificate_serial")
        signature = data.get("signature_data")

        if not token and not cert_serial:
            raise serializers.ValidationError(
                "Требуется либо токен, либо серийный номер сертификата"
            )

        if cert_serial and not signature:
            raise serializers.ValidationError(
                "Требуется signature_data при использовании сертификата"
            )

        return data
