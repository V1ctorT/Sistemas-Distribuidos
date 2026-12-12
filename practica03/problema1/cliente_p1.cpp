#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cctype>
#include <cerrno>
#include <cstring>
#include <iostream>
#include <string>

constexpr const char* IP_DEFECTO = "127.0.0.1";
constexpr int PUERTO_DEFECTO = 3001;
constexpr size_t TAM_MAX = 1024;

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
    std::string ip_servidor = (argc >= 2) ? argv[1] : IP_DEFECTO;
    int puerto = PUERTO_DEFECTO;
    if (argc >= 3 && !parsear_puerto(argv[2], puerto)) {
        std::cerr << "Puerto invalido (debe ser 1..65535): " << argv[2] << "\n";
        return 1;
    }

    int sock = socket(AF_INET, SOCK_DGRAM, 0);
    if (sock < 0) {
        std::perror("socket");
        return errno;
    }

    timeval tv{5, 0};
    if (setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv)) < 0) {
        std::perror("setsockopt(SO_RCVTIMEO)");
    }

    sockaddr_in servidor{};
    servidor.sin_family = AF_INET;
    servidor.sin_port = htons(static_cast<uint16_t>(puerto));
    if (inet_aton(ip_servidor.c_str(), &servidor.sin_addr) == 0) {
        std::cerr << "Direccion IP invalida: " << ip_servidor << "\n";
        close(sock);
        return 1;
    }

    std::cout << "[Cliente P1 - UDP] Conectado a " << ip_servidor << ":" << puerto << "\n";
    std::cout << "Escribe mensajes para enviar al servidor (escribe 'salir' para terminar):\n";

    int rc = 0;
    std::string linea;
    while (true) {
        std::cout << "> " << std::flush;
        if (!std::getline(std::cin, linea)) {
            break;
        }
        if (linea.empty()) {
            continue;
        }

        ssize_t enviados = sendto(
            sock,
            linea.c_str(),
            linea.size() + 1,
            0,
            reinterpret_cast<const sockaddr*>(&servidor),
            sizeof(servidor)
        );
        if (enviados < 0) {
            std::perror("sendto");
            rc = 1;
            break;
        }

        char buffer[TAM_MAX]{};
        sockaddr_in origen{};
        socklen_t tam_origen = sizeof(origen);
        ssize_t recibidos = recvfrom(
            sock,
            buffer,
            TAM_MAX - 1,
            0,
            reinterpret_cast<sockaddr*>(&origen),
            &tam_origen
        );
        if (recibidos < 0) {
            std::perror("recvfrom");
            rc = 1;
            break;
        }

        buffer[recibidos] = '\0';
        std::cout << buffer << "\n";

        if (linea == "salir" || linea == "SALIR") {
            break;
        }
    }

    close(sock);
    return rc;
}
