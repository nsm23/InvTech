from django.db import models

class Location(models.Model):
    building = models.CharField('Здание', max_length=200)
    floor = models.CharField('Этаж', max_length=3)
    place = models.CharField('Место', max_length=150, help_text='опенспейс место 22')

    class Meta:
        verbose_name = 'Локация'
        verbose_name_plural = 'Локации'
        unique_together = ('building', 'floor', 'place')

    def __str__(self):
        return f'{self.building}, {self.floor}, {self.place}'
