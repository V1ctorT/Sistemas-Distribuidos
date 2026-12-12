#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cctype>
#include <cerrno>
#include <csignal>
#include <cstring>
#include <iostream>
#include <string>

constexpr int PUERTO_DEFECTO = 3001;
constexpr size_t TAM_MAX = 1024;

volatile sig_atomic_t ejecutando = 1;

void manejar_senal(int) {
    ejecutando = 0;
}

bool parsear_puerto(const std::string& s, int& puerto_out) {
    if (s.empty()) return false;
    for (unsigned char c : s) {
        if (!std::isdigit(c)) return false;
    }
    try {
        long val = std::stol(s);
        if (val < 1 || val > 65535) return false;
        puerto_out = static_cast<int>(val);
        return true;
    } catch (...) {
        return false;
    }
}

int main(int argc, char* argv[]) {
    struct sigaction sa{};
    sa.sa_handler = manejar_senal;
    sigemptyset(&sa.sa_mask);
    sigaction(SIGINT, &sa, nullptr);
    sigaction(SIGTERM, &sa, nullptr);

    int puerto = PUERTO_DEFECTO;
    bool modo_once = false;

    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--once") {
            modo_once = true;
        } else if (arg[0] == '-') {
            std::cerr << "Opcion desconocida: " << arg << "\n";
            return 1;
        } else {
            if (!parsear_puerto(arg, puerto)) {
                std::cerr << "Puerto invalido (debe ser 1..65535): " << arg << "\n";
                return 1;
            }
        }
    }

    int sock = socket(AF_INET, SOCK_DGRAM, 0);
    if (sock < 0) {
        std::perror("socket");
        return errno;
    }

    int opt = 1;
    if (setsockopt(sock, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt)) < 0) {
        std::perror("setsockopt(SO_REUSEADDR)");
    }

    sockaddr_in direc{};
    direc.sin_family = AF_INET;
    direc.sin_port = htons(static_cast<uint16_t>(puerto));
    direc.sin_addr.s_addr = INADDR_ANY;

    if (bind(sock, reinterpret_cast<const sockaddr*>(&direc), sizeof(direc)) < 0) {
        std::perror("bind");
        close(sock);
        return errno;
    }

    std::cout << "[Servidor P1 - UDP] Escuchando en puerto " << puerto << "...\n" << std::flush;

    int contador = 0;
    while (ejecutando) {
        char buffer[TAM_MAX]{};
        sockaddr_in cliente{};
        socklen_t tam_cliente = sizeof(cliente);

        ssize_t recibidos = recvfrom(
            sock,
            buffer,
            TAM_MAX - 1,
            0,
            reinterpret_cast<sockaddr*>(&cliente),
            &tam_cliente
        );
        if (recibidos < 0) {
            if (errno == EINTR && !ejecutando) {
                break;
            }
            std::perror("recvfrom");
            break;
        }

        buffer[recibidos] = '\0';
        std::string mensaje(buffer);
        // Eliminar salto de linea final si existe
        while (!mensaje.empty() && (mensaje.back() == '\n' || mensaje.back() == '\r')) {
            mensaje.pop_back();
        }

        char ip_cliente[INET_ADDRSTRLEN]{};
        inet_ntop(AF_INET, &cliente.sin_addr, ip_cliente, sizeof(ip_cliente));
        uint16_t puerto_cliente = ntohs(cliente.sin_port);

        ++contador;
        std::cout << "[Cliente " << ip_cliente << ":" << puerto_cliente << "] " << mensaje << "\n" << std::flush;

        std::string respuesta;
        if (mensaje == "salir" || mensaje == "SALIR") {
            respuesta = "[Servidor] Sesion finalizada. Hasta luego!";
        } else {
            respuesta = "[Servidor] Recibido (#" + std::to_string(contador) + "): " + mensaje;
        }

        ssize_t enviados = sendto(
            sock,
            respuesta.c_str(),
            respuesta.size() + 1,
            0,
            reinterpret_cast<const sockaddr*>(&cliente),
            tam_cliente
        );
        if (enviados < 0) {
            std::perror("sendto");
        }

        if (modo_once && (mensaje == "salir" || mensaje == "SALIR")) {
            break;
        }
    }

    close(sock);
    return 0;
}
