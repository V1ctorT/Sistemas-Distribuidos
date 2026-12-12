#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cctype>
#include <cerrno>
#include <cstring>
#include <iostream>
#include <string>

constexpr int PUERTO = 3000;
constexpr const char* DIR_SERV = "127.0.0.1";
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
    std::string ip_servidor = (argc >= 2) ? argv[1] : DIR_SERV;
    int puerto = PUERTO;
    if (argc >= 3 && !parsear_puerto(argv[2], puerto)) {
        std::cerr << "Puerto invalido (debe ser 1..65535): " << argv[2] << "\n";
        return 1;
    }

    // Abre socket tipo datagrama (UDP)
    int desc_socket = socket(AF_INET, SOCK_DGRAM, 0);
    if (desc_socket < 0) {
        std::perror("socket");
        return errno;
    }

    timeval tv{5, 0};
    if (setsockopt(desc_socket, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv)) < 0) {
        std::perror("setsockopt(SO_RCVTIMEO)");
    }

    // Inicio de puerto y direccion de servidor
    sockaddr_in dest{};
    dest.sin_family = AF_INET;
    dest.sin_port = htons(static_cast<uint16_t>(puerto));
    if (inet_aton(ip_servidor.c_str(), &dest.sin_addr) == 0) {
        std::cerr << "Direccion IP invalida: " << ip_servidor << "\n";
        close(desc_socket);
        return 1;
    }

    // Envia mensaje de inicio
    const std::string men = "Iniciando";
    ssize_t enviados = sendto(
        desc_socket,
        men.c_str(),
        men.size() + 1,
        0,
        reinterpret_cast<const sockaddr*>(&dest),
        sizeof(dest)
    );
    if (enviados < 0) {
        std::perror("sendto");
        close(desc_socket);
        return errno;
    }

    // Recibe mensaje del servidor
    char bufer[TAM_MAX]{};
    socklen_t tam_estruc = sizeof(dest);
    ssize_t recibidos = recvfrom(
        desc_socket,
        bufer,
        TAM_MAX - 1,
        0,
        reinterpret_cast<sockaddr*>(&dest),
        &tam_estruc
    );
    if (recibidos < 0) {
        std::perror("recvfrom");
        close(desc_socket);
        return errno;
    }

    bufer[recibidos] = '\0';
    std::cout << "Respuesta del servidor: " << bufer << "\n";

    // Cierra conexion
    close(desc_socket);
    return 0;
}
