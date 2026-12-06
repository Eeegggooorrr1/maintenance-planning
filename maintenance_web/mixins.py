from django.http import Http404


class DataMixin:
    page_title = ""

    def get_page_title(self):
        return self.page_title

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = self.get_page_title()
        return context

    def paginate_queryset(self, queryset, page_size):
        paginator = self.get_paginator(
            queryset,
            page_size,
            orphans=self.get_paginate_orphans(),
            allow_empty_first_page=self.get_allow_empty(),
        )
        number = self.kwargs.get(self.page_kwarg) or self.request.GET.get(
            self.page_kwarg
        )
        if paginator.num_pages == 0:
            raise Http404("Страница не найдена.")
        page = paginator.get_page(
            paginator.num_pages if number == "last" else number
        )
        return paginator, page, page.object_list, page.has_other_pages()
