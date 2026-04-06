from rest_framework.filters import OrderingFilter


class CustomOrdering(OrderingFilter):
    """Filtre d'ordonnancement personnalisé."""
    
    def filter_queryset(self, request, queryset, view):
        ordering = self.get_ordering(request, queryset, view)
        
        if ordering:
            return queryset.order_by(*ordering)
        
        return queryset
    
    def get_ordering(self, request, queryset, view):
        """Récupère les paramètres d'ordonnancement de la requête."""
        params = request.query_params.get(self.ordering_param)
        if params:
            fields = [param.strip() for param in params.split(',')]
            ordering = self.remove_invalid_fields(queryset, fields, view, request)
            if ordering:
                return ordering
        
        return self.get_default_ordering(view)