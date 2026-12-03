#pragma once
#include "Messages.h"
#include <algorithm>
#include <cmath>

class Pase {
    EstadoPelota e{};
    Acciones previas[2]{};
    PuntoPelota inicio{}, velocidad{};
    float tiempo = 0, duracion = 1, rapidez = 10, espera = 0;

    static float horizontal(PuntoPelota a, PuntoPelota b) {
        return std::hypot(a.x-b.x, a.z-b.z);
    }
    void tomar(int i, PuntoPelota mano) {
        e.jugador = static_cast<uint8_t>(i+1);
        e.posicion = mano;
        e.fase = Fase::EnMano;
        ++e.turno;
    }
    void cambiarBate(int i, PuntoPelota pie) {
        int equipado = e.bate[i];
        if (equipado >= 0) {
            e.bates[equipado] = {pie.x, 0.18f, pie.z};
            e.bate[i] = -1;
            return;
        }
        float alcance = 2.0f;
        for (int b = 0; b < 4; ++b) {
            float d = horizontal(pie, e.bates[b]);
            if (b != e.bate[1-i] && d <= alcance) {
                e.bate[i] = static_cast<int8_t>(b);
                alcance = d;
            }
        }
    }
    void caer() {
        e.fase = Fase::Suelta;
        e.posicion.y = 0.15f;
        e.jugador = 0;
        espera = 0.25f;
    }
public:
    Pase() {
        e.bate[0] = e.bate[1] = -1;
        e.bates[0] = {-27.956f,1.7943f,-0.7471f};
        e.bates[1] = {-28.303f,1.7943f,-7.1208f};
        e.bates[2] = {-28.559f,1.7943f,-3.771f};
        e.bates[3] = {-28.676f,1.7943f,-1.3227f};
        tomar(0, {});
    }
    const EstadoPelota& actual() const { return e; }

    void actualizar(float dt, const PuntoPelota pies[], const PuntoPelota manos[],
                    const float yaw[], const Acciones acciones[], bool conectado,
                    bool (*dentro)(float,float)) {
        bool pulsado[2]{};
        for (int i=0; i<(conectado ? 2 : 1); ++i) {
            if (acciones[i].cambioBate != previas[i].cambioBate) cambiarBate(i, pies[i]);
            pulsado[i] = acciones[i].intento != previas[i].intento &&
                         acciones[i].turnoIntento == e.turno;
            previas[i] = acciones[i];
        }
        bool habilitado = conectado && ((e.bate[0]>=0) != (e.bate[1]>=0));
        if (habilitado != bool(e.activo)) {
            e.activo = habilitado;
            e.racha = 0;
            ++e.turno;
            if (e.fase == Fase::Pase || e.fase == Fase::Batazo) caer();
        }
        if (e.fase == Fase::Suelta) {
            espera -= dt;
            if (espera > 0) return;
            float a = horizontal(pies[0],e.posicion), b = horizontal(pies[1],e.posicion);
            int i = conectado && b<a ? 1 : 0;
            if ((i==0 ? a : b) <= 1.4f) tomar(i, manos[i]);
            return;
        }
        int i = e.jugador-1;
        if (e.fase == Fase::EnMano) {
            e.posicion = manos[i];
            if (!habilitado || acciones[i].turnoPase != e.turno) return;
            rapidez = 8.0f + 12.0f * acciones[i].carga / 255.0f;
            inicio = e.posicion;
            duracion = std::clamp(horizontal(inicio, manos[1-i]), 5.0f, 45.0f) / rapidez;
            tiempo = 0;
            e.jugador = static_cast<uint8_t>(2-i);
            e.fase = Fase::Pase;
            return;
        }
        if (e.fase == Fase::Batazo) {
            float x=e.posicion.x+velocidad.x*dt, z=e.posicion.z+velocidad.z*dt;
            if (dentro(x,z)) { e.posicion.x=x; e.posicion.z=z; }
            else { velocidad.x=0; velocidad.z=0; }
            e.posicion.y += velocidad.y*dt - 4.905f*dt*dt;
            velocidad.y -= 9.81f*dt;
            if (e.posicion.y <= 0.15f) caer();
            return;
        }
        tiempo += dt;
        float t = std::clamp(tiempo/duracion,0.0f,1.0f);
        PuntoPelota meta = manos[i];
        e.posicion = {inicio.x+(meta.x-inicio.x)*t,
                      inicio.y+(meta.y-inicio.y)*t+6.0f*t*(1-t),
                      inicio.z+(meta.z-inicio.z)*t};
        if (pulsado[i] && t>=0.5f && std::hypot(horizontal(e.posicion,meta),e.posicion.y-meta.y)<=2.0f) {
            if (e.bate[i]<0) { ++e.racha; tomar(i,meta); }
            else {
                float rad = yaw[i]*0.01745329252f;
                velocidad = {rapidez*std::cos(rad),5.0f,rapidez*std::sin(rad)};
                e.fase = Fase::Batazo;
            }
        } else if (tiempo >= duracion+0.18f) {
            e.racha = 0;
            caer();
        }
    }
};
