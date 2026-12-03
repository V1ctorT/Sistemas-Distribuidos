#pragma once
#include "Messages.h"
#include <algorithm>
#include <cmath>

// El turno identifica una recepción. Cero en una solicitud significa "sin pase".
class Pase {
    EstadoPelota estado{};
    PuntoPelota salida{};
    float tiempo = 0, duracion = 1;

public:
    Pase() { estado.turno = 1; estado.jugador = 1; }

    const EstadoPelota& actual() const { return estado; }

    void actualizar(float dt, PuntoPelota mano1, PuntoPelota mano2,
                    uint32_t solicitud1, uint32_t solicitud2) {
        PuntoPelota destino = estado.jugador == 1 ? mano1 : mano2;
        if (!estado.enVuelo) {
            estado.posicion = destino;
            uint32_t solicitud = estado.jugador == 1 ? solicitud1 : solicitud2;
            if (solicitud != estado.turno) return;

            salida = destino;
            estado.jugador = estado.jugador == 1 ? 2 : 1;
            destino = estado.jugador == 1 ? mano1 : mano2;
            float distancia = std::hypot(destino.x - salida.x, destino.z - salida.z);
            duracion = std::clamp(distancia / 12.0f, 0.4f, 2.0f);
            tiempo = 0;
            estado.enVuelo = 1;
        }
        tiempo += dt;
        if (tiempo >= duracion) {
            estado.posicion = destino;
            estado.enVuelo = 0;
            if (++estado.turno == 0) ++estado.turno;
            return;
        }
        float t = tiempo / duracion;
        float arco = 0.5f * 9.81f * duracion * duracion * t * (1.0f - t);
        estado.posicion = {salida.x + (destino.x - salida.x) * t,
                           salida.y + (destino.y - salida.y) * t + arco,
                           salida.z + (destino.z - salida.z) * t};
    }
};
