# views.py
from rest_framework import generics, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.throttling import UserRateThrottle, AnonRateThrottle
from django.contrib.auth.models import User, Group
from django.shortcuts import get_object_or_404
from .models import Category, MenuItem, Cart, Order, OrderItem
from .serializers import (
    CategorySerializer, MenuItemSerializer, CartSerializer,
    OrderSerializer, UserSerializer, UserRegistrationSerializer
)
from .permissions import IsManager, IsDeliveryCrew
from decimal import Decimal

# User Management Views
class UserRegistrationView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = UserRegistrationSerializer
    throttle_classes = [AnonRateThrottle]

@api_view(['GET', 'POST', 'DELETE'])
@permission_classes([IsAdminUser])
def managers(request):
    """Admin can view, add, or remove users from manager group"""
    managers_group = Group.objects.get_or_create(name='Manager')[0]
    
    if request.method == 'GET':
        managers = managers_group.user_set.all()
        serializer = UserSerializer(managers, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        username = request.data.get('username')
        if username:
            user = get_object_or_404(User, username=username)
            managers_group.user_set.add(user)
            return Response({'message': f'User {username} added to managers'}, 
                          status=status.HTTP_201_CREATED)
        return Response({'error': 'Username required'}, 
                       status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        username = request.data.get('username')
        if username:
            user = get_object_or_404(User, username=username)
            managers_group.user_set.remove(user)
            return Response({'message': f'User {username} removed from managers'}, 
                          status=status.HTTP_200_OK)
        return Response({'error': 'Username required'}, 
                       status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET', 'POST', 'DELETE'])
@permission_classes([IsAuthenticated, IsManager])
def delivery_crew(request):
    """Managers can view, add, or remove users from delivery crew group"""
    delivery_group = Group.objects.get_or_create(name='Delivery crew')[0]
    
    if request.method == 'GET':
        delivery_crew = delivery_group.user_set.all()
        serializer = UserSerializer(delivery_crew, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        username = request.data.get('username')
        if username:
            user = get_object_or_404(User, username=username)
            delivery_group.user_set.add(user)
            return Response({'message': f'User {username} added to delivery crew'}, 
                          status=status.HTTP_201_CREATED)
        return Response({'error': 'Username required'}, 
                       status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        username = request.data.get('username')
        if username:
            user = get_object_or_404(User, username=username)
            delivery_group.user_set.remove(user)
            return Response({'message': f'User {username} removed from delivery crew'}, 
                          status=status.HTTP_200_OK)
        return Response({'error': 'Username required'}, 
                       status=status.HTTP_400_BAD_REQUEST)

# Category Views
class CategoryListCreateView(generics.ListCreateAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    throttle_classes = [UserRateThrottle]
    
    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAdminUser()]
        return [IsAuthenticated()]

# Menu Item Views
class MenuItemListCreateView(generics.ListCreateAPIView):
    serializer_class = MenuItemSerializer
    throttle_classes = [UserRateThrottle]
    
    def get_queryset(self):
        queryset = MenuItem.objects.select_related('category').all()
        
        # Filter by category
        category_slug = self.request.query_params.get('category')
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)
        
        # Filter by featured (item of the day)
        featured = self.request.query_params.get('featured')
        if featured:
            queryset = queryset.filter(featured=True)
        
        # Ordering
        ordering = self.request.query_params.get('ordering')
        if ordering:
            queryset = queryset.order_by(ordering)
        
        return queryset
    
    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAdminUser()]
        return [IsAuthenticated()]

class MenuItemDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = MenuItem.objects.all()
    serializer_class = MenuItemSerializer
    throttle_classes = [UserRateThrottle]
    
    def get_permissions(self):
        if self.request.method in ['PUT', 'PATCH', 'DELETE']:
            if self.request.method == 'PATCH' and 'featured' in self.request.data:
                # Allow managers to update featured status
                return [IsAuthenticated(), IsManager()]
            return [IsAdminUser()]
        return [IsAuthenticated()]
    
    def patch(self, request, *args, **kwargs):
        # Allow managers to only update featured field
        if not request.user.is_staff and 'featured' in request.data:
            instance = self.get_object()
            instance.featured = request.data.get('featured')
            instance.save()
            serializer = self.get_serializer(instance)
            return Response(serializer.data)
        return super().patch(request, *args, **kwargs)

# Cart Views
class CartListCreateView(generics.ListCreateAPIView):
    serializer_class = CartSerializer
    permission_classes = [IsAuthenticated]
    throttle_classes = [UserRateThrottle]
    
    def get_queryset(self):
        return Cart.objects.filter(user=self.request.user).select_related('menuitem')
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
    
    def delete(self, request):
        Cart.objects.filter(user=request.user).delete()
        return Response({'message': 'Cart cleared'}, status=status.HTTP_204_NO_CONTENT)

# Order Views
class OrderListCreateView(generics.ListCreateAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    throttle_classes = [UserRateThrottle]
    
    def get_queryset(self):
        user = self.request.user
        
        # Delivery crew sees assigned orders
        if user.groups.filter(name='Delivery crew').exists():
            return Order.objects.filter(delivery_crew=user)
        
        # Managers see all orders
        elif user.groups.filter(name='Manager').exists():
            return Order.objects.all()
        
        # Customers see their own orders
        else:
            return Order.objects.filter(user=user)
    
    def create(self, request, *args, **kwargs):
        cart_items = Cart.objects.filter(user=request.user)
        
        if not cart_items.exists():
            return Response({'error': 'Cart is empty'}, 
                          status=status.HTTP_400_BAD_REQUEST)
        
        # Calculate total
        total = sum(item.price for item in cart_items)
        
        # Create order
        order = Order.objects.create(user=request.user, total=total)
        
        # Create order items from cart
        for cart_item in cart_items:
            OrderItem.objects.create(
                order=order,
                menuitem=cart_item.menuitem,
                quantity=cart_item.quantity,
                unit_price=cart_item.unit_price,
                price=cart_item.price
            )
        
        # Clear cart
        cart_items.delete()
        
        serializer = self.get_serializer(order)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

class OrderDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    throttle_classes = [UserRateThrottle]
    
    def get_queryset(self):
        user = self.request.user
        
        # Delivery crew can access assigned orders
        if user.groups.filter(name='Delivery crew').exists():
            return Order.objects.filter(delivery_crew=user)
        
        # Managers can access all orders
        elif user.groups.filter(name='Manager').exists():
            return Order.objects.all()
        
        # Customers can access their own orders
        else:
            return Order.objects.filter(user=user)
    
    def patch(self, request, *args, **kwargs):
        order = self.get_object()
        
        # Managers can assign delivery crew
        if request.user.groups.filter(name='Manager').exists():
            delivery_crew_id = request.data.get('delivery_crew_id')
            if delivery_crew_id:
                delivery_user = get_object_or_404(User, id=delivery_crew_id)
                if delivery_user.groups.filter(name='Delivery crew').exists():
                    order.delivery_crew = delivery_user
                    order.save()
                    serializer = self.get_serializer(order)
                    return Response(serializer.data)
                return Response({'error': 'User is not in delivery crew'}, 
                              status=status.HTTP_400_BAD_REQUEST)
        
        # Delivery crew can update status
        elif request.user.groups.filter(name='Delivery crew').exists():
            if 'status' in request.data:
                order.status = request.data.get('status')
                order.save()
                serializer = self.get_serializer(order)
                return Response(serializer.data)
        
        return Response({'error': 'Unauthorized'}, 
                       status=status.HTTP_403_FORBIDDEN)
    
    def delete(self, request, *args, **kwargs):
        # Only managers can delete orders
        if request.user.groups.filter(name='Manager').exists():
            return super().delete(request, *args, **kwargs)
        return Response({'error': 'Unauthorized'}, 
                       status=status.HTTP_403_FORBIDDEN)