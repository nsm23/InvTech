from django.db import models


class Location(models.Model):
    region = models.CharField(
        "Регион", max_length=100, blank=True, help_text="Например: Московская область")
    city = models.CharField("Город", max_length=100)
    street = models.CharField("Улица", max_length=200, blank=True)
    building = models.CharField("Здание", max_length=200)
    floor = models.CharField("Этаж", max_length=3)
    place = models.CharField("Место", max_length=150,
                             help_text="опенспейс место 22")

    class Meta:
        verbose_name = "Локация"
        verbose_name_plural = "Локации"
        unique_together = ("region", "city", "street",
                           "building", "floor", "place")

    def __str__(self):
        parts = []
        if self.region:
            parts.append(self.region)
        parts.extend([self.city, self.building, f"эт.{self.floor}"])
        if self.place:
            parts.append(self.place)
        return ", ".join(parts)

    @property
    def full_address(self):
        parts = []
        if self.region:
            parts.append(self.region)
        parts.append(self.city)
        if self.street:
            parts.append(self.street)
        parts.append(self.building)
        parts.append(f"этаж {self.floor}")
        if self.place:
            parts.append(f"место {self.place}")
        return ", ".join(parts)
