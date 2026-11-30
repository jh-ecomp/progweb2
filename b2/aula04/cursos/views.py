from django.shortcuts import render, redirect
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from .models import Cursos, Aulas, Comentarios
import json

# Create your views here.

def home(request: HttpRequest) -> HttpResponse | HttpResponseRedirect:
    if request.session.get('usuario'):
        cursos =  Cursos.objects.all()
        request_usuario = request.session.get('usuario', '')
        return render(request, 'home.html', {'cursos': cursos, 'request_usuario': request_usuario})
    else:
        return redirect('/auth/login/?status=2')

def sair(request: HttpRequest) -> HttpResponseRedirect:
    request.session.flush()
    return redirect('/auth/login/')

def curso(request: HttpRequest, id: int) -> HttpResponse | HttpResponseRedirect:
    if request.session.get('usuario'):
        aulas = Aulas.objects.filter(curso = id)
        reques_usuario = request.session.get('usuario')
        return render(request, 'curso.html', {'aulas': aulas, 'reques_usuario': reques_usuario})
    else:
        return redirect('/auth/login?status=2')

def aula(request: HttpRequest, id: int) -> HttpResponse | HttpResponseRedirect:
    if request.session.get('usuario'):
        aula_instancia = Aulas.objects.get(id = id)
        comentarios = Comentarios.objects.filter(aula=id).order_by('-data')
        return render(request, 'aula.html', {'aula': aula_instancia, 'usuario': request.session.get('usuario', ''), 'comentarios': comentarios})
    else:
        return redirect('/auth/login/?status=2')

def comentarios(request: HttpRequest) -> HttpResponse:
    usuario_id = int(request.POST.get('usuario_id', ''))
    comentario = request.POST.get('comentario')
    aula_id = int(request.POST.get('aula_id', ''))

    comentario_instancia = Comentarios(usuario_id=usuario_id, comentario=comentario, aula_id=aula_id)
    comentario_instancia.save()

    comentarios = Comentarios.objects.filter(aula=aula_id).order_by('-data')
    somente_nomes = [i.usuario.nome for i in comentarios]
    somente_comentarios = [i.comentario for i in comentarios]
    comentarios = list(zip(somente_nomes, somente_comentarios))

    return HttpResponse(json.dumps({'status': '1', 'comentarios': comentarios}))

def dashboard_admin(request: HttpRequest) -> HttpResponse:
    return HttpResponse()