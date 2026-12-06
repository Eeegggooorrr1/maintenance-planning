from django import forms
from django.utils import timezone

from devices.models import Device

from .models import Task

SORT_OPTIONS = {
    "date": ("scheduled_date", "Сначала ранние"),
    "-date": ("-scheduled_date", "Сначала поздние"),
    "priority": ("priority", "По приоритету"),
    "device": ("device__name", "По устройству"),
}


class TaskFilterForm(forms.Form):
    q = forms.CharField(label="Поиск", required=False, max_length=200)
    until = forms.DateField(
        label="До даты",
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}),
        error_messages={"invalid": "Укажите корректную дату."},
    )
    device = forms.IntegerField(label="Устройство", required=False)
    status = forms.ChoiceField(
        label="Статус",
        required=False,
        choices=[("", "Незавершённые"), *Task.Status.choices],
    )
    sort = forms.ChoiceField(
        label="Сортировка",
        required=False,
        initial="date",
        choices=[(key, label) for key, (_, label) in SORT_OPTIONS.items()],
    )

    def __init__(self, *args, devices, **kwargs):
        super().__init__(*args, **kwargs)
        choices = forms.ModelChoiceField(queryset=devices, empty_label="Все")
        self.fields["device"].widget = choices.widget
        self.fields["device"].widget.choices = choices.choices
        style_form(self)

    def clean_device(self):
        value = self.cleaned_data["device"]
        if value is not None and not 0 < value < 2**63:
            raise forms.ValidationError("Укажите корректный идентификатор.")
        return value


def style_form(form):
    for field in form.fields.values():
        field.widget.attrs["class"] = (
            "form-select"
            if isinstance(field.widget, forms.Select)
            else "form-control"
        )


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = (
            "device",
            "title",
            "scheduled_date",
            "description",
            "priority",
            "photo",
        )
        widgets = {
            "scheduled_date": forms.DateInput(
                format="%Y-%m-%d", attrs={"type": "date"}
            ),
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.owner = owner
        self.fields["device"].queryset = Device.objects.filter(owner=owner)
        style_form(self)

    def clean_scheduled_date(self):
        value = self.cleaned_data["scheduled_date"]
        if (
            value < timezone.localdate()
            and value != self.instance.scheduled_date
        ):
            raise forms.ValidationError(
                "Дата новой задачи не может быть в прошлом."
            )
        return value

    def clean_photo(self):
        photo = self.cleaned_data.get("photo")
        if photo and "photo" in self.files:
            if photo.size > 5 * 1024 * 1024:
                raise forms.ValidationError(
                    "Размер фотографии не должен превышать 5 МБ."
                )
            if photo.image.format not in {"JPEG", "PNG", "WEBP"}:
                raise forms.ValidationError(
                    "Загрузите изображение JPEG, PNG или WebP."
                )
        return photo

    def clean(self):
        data = super().clean()
        device = data.get("device")
        day = data.get("scheduled_date")
        if device and day:
            conflicts = (
                Task.objects.active().for_date(day).filter(device=device)
            )
            if self.instance.pk:
                conflicts = conflicts.exclude(pk=self.instance.pk)
            if conflicts.exists():
                self.add_error(
                    None,
                    "На эту дату у устройства уже есть незавершённая задача.",
                )
        return data
