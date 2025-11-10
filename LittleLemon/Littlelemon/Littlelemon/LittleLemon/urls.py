# urls.py (main app urls)
from django.urls import path
from . import views
from rest_framework.authtoken.views import obtain_auth_token

urlpatterns = [
    # Authentication
    path('auth/register/', views.UserRegistrationView.as_view(), name='register'),
    path('auth/token/login/', obtain_auth_token, name='api_token_auth'),
    
    # User Management
    path('groups/manager/users/', views.managers, name='managers'),
    path('groups/delivery-crew/users/', views.delivery_crew, name='delivery-crew'),
    
    # Categories
    path('categories/', views.CategoryListCreateView.as_view(), name='category-list'),
    
    # Menu Items
    path('menu-items/', views.MenuItemListCreateView.as_view(), name='menu-items'),
    path('menu-items/<int:pk>/', views.MenuItemDetailView.as_view(), name='menu-item-detail'),
    
    # Cart
    path('cart/menu-items/', views.CartListCreateView.as_view(), name='cart'),
    
    # Orders
    path('orders/', views.OrderListCreateView.as_view(), name='orders'),
    path('orders/<int:pk>/', views.OrderDetailView.as_view(), name='order-detail'),
]
