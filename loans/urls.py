from django.urls import path

from loans import views

app_name = "loans"

urlpatterns = [
    path("loans/", views.loan_list, name="loan_list"),
    path("loans/<int:pk>/", views.loan_detail, name="loan_detail"),
]
