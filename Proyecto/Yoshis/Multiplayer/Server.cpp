#include "Server.h"
#include <cmath>

bool dentroEscenario(glm::vec2 punto); // Definida en Limites.h, incluido por el principal.

Server::Server() : serverSocket(INVALID_SOCKET), serverAddress{}, clientAddress{},
    clientConnected(false), sequence(0), clientKeys(0),
    player1X(-2), player1Y(0.5f), player1Z(0), player1Yaw(0),
    player2X(2), player2Y(0.5f), player2Z(0), player2Yaw(0), speed(5) {}

bool Server::iniciarServidor(int puerto) {
    WSADATA data{};
    if (WSAStartup(MAKEWORD(2, 2), &data) != 0) return false;
    serverSocket = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (serverSocket == INVALID_SOCKET) {
        WSACleanup();
        return false;
    }
    serverAddress.sin_family = AF_INET;
    serverAddress.sin_port = htons(puerto);
    serverAddress.sin_addr.s_addr = htonl(INADDR_ANY);
    u_long modo = 1;
    if (bind(serverSocket, reinterpret_cast<sockaddr*>(&serverAddress), sizeof(serverAddress)) == SOCKET_ERROR ||
        ioctlsocket(serverSocket, FIONBIO, &modo) == SOCKET_ERROR) {
        cerrarServidor();
        return false;
    }
    return true;
}

void Server::recibirMensajes() {
    for (;;) {
        ClientMessage entrada{};
        sockaddr_in origen{};
        int tam = sizeof(origen);
        int n = recvfrom(serverSocket, reinterpret_cast<char*>(&entrada), sizeof(entrada), 0,
            reinterpret_cast<sockaddr*>(&origen), &tam);
        if (n == SOCKET_ERROR) break;
        if (n != sizeof(entrada) || entrada.magic != NET_MAGIC || !std::isfinite(entrada.yaw)) continue;
        if (clientConnected && (origen.sin_addr.s_addr != clientAddress.sin_addr.s_addr ||
            origen.sin_port != clientAddress.sin_port || entrada.sequence <= ultimaEntrada)) continue;
        clientConnected = true;
        clientAddress = origen;
        ultimaEntrada = entrada.sequence;
        clientKeys = entrada.keys;
        player2Yaw = entrada.yaw;
        solicitudCliente = entrada.solicitudPase;
    }
}

void Server::actualizar(float deltaTime, uint8_t localKeys, float yawLocal, Acciones solicitudLocal) {
    player1Yaw = yawLocal;
    auto mover = [&](float& x, float& z, uint8_t teclas, float yaw) {
        int avance = int(bool(teclas & KEY_W)) - int(bool(teclas & KEY_S));
        int lateral = int(bool(teclas & KEY_D)) - int(bool(teclas & KEY_A));
        if (avance == 0 && lateral == 0) return;
        float angulo = glm::radians(yaw);
        glm::vec2 frente(std::cos(angulo), std::sin(angulo));
        glm::vec2 derecha(-frente.y, frente.x);
        glm::vec2 paso = frente * float(avance) + derecha * float(lateral);
        glm::vec2 destino = glm::vec2(x, z) + glm::normalize(paso) * speed * deltaTime;
        if (dentroEscenario(destino)) {
            x = destino.x;
            z = destino.y;
        }
    };
    mover(player1X, player1Z, localKeys, player1Yaw);
    mover(player2X, player2Z, clientKeys, player2Yaw);

    auto mano = [](float x, float y, float z, float yaw) -> PuntoPelota {
        float a = glm::radians(yaw);
        return {x + 0.65f * std::cos(a) - 0.45f * std::sin(a), y + 1.35f,
                z + 0.65f * std::sin(a) + 0.45f * std::cos(a)};
    };
    PuntoPelota pies[] = {{player1X, player1Y, player1Z}, {player2X, player2Y, player2Z}};
    PuntoPelota manos[] = {mano(player1X, player1Y, player1Z, player1Yaw),
                           mano(player2X, player2Y, player2Z, player2Yaw)};
    float yaw[] = {player1Yaw, player2Yaw};
    Acciones acciones[] = {solicitudLocal, solicitudCliente};
    pase.actualizar(deltaTime, pies, manos, yaw, acciones, clientConnected,
        [](float x, float z) { return dentroEscenario(glm::vec2(x, z)); });
}

void Server::enviarPosiciones() {
    if (!clientConnected) return;
    ServerMessage estado{NET_MAGIC, ++sequence, player1X, player1Y, player1Z, player1Yaw,
        player2X, player2Y, player2Z, player2Yaw, pase.actual()};
    sendto(serverSocket, reinterpret_cast<const char*>(&estado), sizeof(estado), 0,
        reinterpret_cast<const sockaddr*>(&clientAddress), sizeof(clientAddress));
}

void Server::cerrarServidor() {
    if (serverSocket == INVALID_SOCKET) return;
    closesocket(serverSocket);
    serverSocket = INVALID_SOCKET;
    clientConnected = false;
    clientKeys = 0;
    WSACleanup();
}
float Server::getPlayer1X() { return player1X; }
float Server::getPlayer1Y() { return player1Y; }
float Server::getPlayer1Z() { return player1Z; }
float Server::getPlayer1Yaw() { return player1Yaw; }
float Server::getPlayer2X() { return player2X; }
float Server::getPlayer2Y() { return player2Y; }
float Server::getPlayer2Z() { return player2Z; }
float Server::getPlayer2Yaw() { return player2Yaw; }
