from django.db import models


class VisitDaily(models.Model):
    """Aggregated page views per country/province per day.

    No IP address, user agent, cookie, or other visitor identifier is stored.
    The latitude/longitude sums are only used to place a bubble for the
    aggregated region; they never identify a visitor.
    """

    visit_date = models.DateField()
    country_code = models.CharField(max_length=2)
    region_name = models.CharField(max_length=100, default='', blank=True)
    page_views = models.PositiveBigIntegerField(default=0)
    lat_sum = models.FloatField(default=0)
    lon_sum = models.FloatField(default=0)

    class Meta:
        db_table = 'visit_daily'
        constraints = [
            models.UniqueConstraint(
                fields=['visit_date', 'country_code', 'region_name'],
                name='uniq_visit_daily_region',
            ),
        ]

    def __str__(self):
        return f'{self.visit_date} {self.country_code}/{self.region_name}: {self.page_views}'
