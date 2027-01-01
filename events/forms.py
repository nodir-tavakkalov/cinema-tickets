from django import forms
from .models import Review

class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['rating', 'text']
        widgets = {
            # Выпадающий список от 1 до 10
            'rating': forms.Select(
                choices=[(i, str(i)) for i in range(1, 11)], 
                attrs={'class': 'form-select'}
            ),
            # Текстовое поле для отзыва
            'text': forms.Textarea(
                attrs={
                    'class': 'form-control', 
                    'rows': 3, 
                    'placeholder': 'Напишите, что вы думаете о фильме...'
                }
            ),
        }