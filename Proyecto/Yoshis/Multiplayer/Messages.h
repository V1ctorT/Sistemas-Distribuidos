#pragma once

#include <cstdint>

// Identificador de nuestros paquetes
#define NET_MAGIC 0x594F5332

// Teclas del jugador
enum PlayerKeys : uint8_t {
    KEY_NONE = 0,
    KEY_W = 1 << 0,
    KEY_A = 1 << 1,
    KEY_S = 1 << 2,
    KEY_D = 1 << 3
};

// Cliente -> Servidor
#pragma pack(push, 1)

struct PuntoPelota { float x, y, z; };
enum class Fase : uint8_t { EnMano, Pase, Batazo, Suelta };
struct Acciones {
    uint32_t cambioBate, turnoPase, intento, turnoIntento;
    uint8_t carga; // 0..255, medida al soltar Enter.
};
struct EstadoPelota {
    PuntoPelota posicion;
    uint32_t turno, racha;
    uint8_t jugador, activo;
    Fase fase;
    int8_t bate[2]; // Índice del bate equipado, -1 si la mano está libre.
    PuntoPelota bates[4];
};

struct ClientMessage {
    uint32_t magic;
    uint32_t sequence;
    uint8_t keys;
    float yaw;
    Acciones solicitudPase;
};

// Servidor -> Cliente
struct ServerMessage {
    uint32_t magic;
    uint32_t sequence;

    float player1X;
    float player1Y;
    float player1Z;
    float player1Yaw;
    float player2X;
    float player2Y;
    float player2Z;
    float player2Yaw;
    EstadoPelota pelota;
};

#pragma pack(pop)
