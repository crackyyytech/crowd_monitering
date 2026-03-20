from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class SearchFilter:
    def __init__(self, database):
        self.db = database

    def search_records(self, filters):
        start_date = filters.get('start_date') or None
        end_date = filters.get('end_date') or None
        min_count = filters.get('min_count')
        max_count = filters.get('max_count')
        densities = filters.get('density') or None
        if isinstance(densities, str):
            densities = [densities] if densities else None
        sort_by = filters.get('sort_by', 'timestamp')
        sort_order = filters.get('sort_order', 'desc')
        limit = min(int(filters.get('limit', 500)), 2000)

        return self.db.get_records_by_filter(
            start_date=start_date,
            end_date=end_date,
            min_count=int(min_count) if min_count is not None else None,
            max_count=int(max_count) if max_count is not None else None,
            densities=densities,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
        )

    def get_statistics_by_filter(self, filters):
        records = self.search_records(filters)
        if not records:
            return None
        counts = [r['count'] for r in records]
        densities = [r['density'] for r in records]
        return {
            'total_records': len(records),
            'average_count': round(sum(counts) / len(counts), 1),
            'max_count': max(counts),
            'min_count': min(counts),
            'density_distribution': {
                'Low': densities.count('Low'),
                'Medium': densities.count('Medium'),
                'High': densities.count('High'),
                'Danger': densities.count('Danger'),
            },
        }
