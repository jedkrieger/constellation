from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User
   

class Subject(models.Model):
    domain = models.CharField(max_length=20)

    class Meta:
        ordering = ('domain',)
    def __str__(self):
        return self.domain

class Lexicon(models.Model):    
    word = models.CharField(max_length=250)
    root = models.CharField(max_length=250, blank=True)
    sense = models.IntegerField()
    pos = models.CharField(max_length=1, blank=True)
    definition = models.TextField()
    subject = models.ManyToManyField(Subject, related_name='lexicons')
    author = models.ForeignKey(User, on_delete=models.CASCADE,)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('word',)
    def __str__(self):
        return self.word
    

# class concepts(models.Model):    
#     name = models.CharField(max_length=250)
#     definition = models.TextField()
#     author = models.ForeignKey(User, on_delete=models.CASCADE)
#     created = models.DateTimeField(auto_now_add=True)
#     updated = models.DateTimeField(auto_now=True)

#     class Meta:
#         ordering = ('name',)
#     def __str__(self):
#         return self.name
    

# class roots(models.Model):    
#     name = models.CharField(max_length=250)
#     definition = models.TextField()
#     author = models.ForeignKey(User, on_delete=models.CASCADE)
#     created = models.DateTimeField(auto_now_add=True)
#     updated = models.DateTimeField(auto_now=True)

#     class Meta:
#         ordering = ('name',)
#     def __str__(self):
#         return self.name
    
# class morpheme(models.Model):    
#     name = models.CharField(max_length=250)
#     position = models.CharField(max_length=10)
#     rules = models.CharField(max_length=10)
#     meaning = models.CharField(max_length=10)
#     definition = models.TextField()
#     author = models.ForeignKey(User, on_delete=models.CASCADE)
#     created = models.DateTimeField(auto_now_add=True)
#     updated = models.DateTimeField(auto_now=True)

#     class Meta:
#         ordering = ('name',)
#     def __str__(self):
#         return self.name