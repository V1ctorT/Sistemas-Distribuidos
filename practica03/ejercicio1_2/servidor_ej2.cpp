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
    int puerto = PUERTO;
    if (argc >= 2 && !parsear_puerto(argv[1], puerto)) {
        std::cerr << "Puerto invalido (debe ser 1..65535): " << argv[1] << "\n";
        return 1;
    }

    std::cout << "Inicio\n" << std::flush;

    // Abre socket tipo datagrama (UDP)
    int desc_socket = socket(AF_INET, SOCK_DGRAM, 0);
    if (desc_socket < 0) {
        std::perror("socket");
        return errno;
    }

    sockaddr_in direc{};
    direc.sin_family = AF_INET;
    direc.sin_port = htons(static_cast<uint16_t>(puerto));
    direc.sin_addr.s_addr = INADDR_ANY;

    if (bind(desc_socket, reinterpret_cast<const sockaddr*>(&direc), sizeof(direc)) < 0) {
        std::perror("bind");
        close(desc_socket);
        return errno;
    }

    char men[TAM_MAX]{};
    sockaddr_in dest{};
    socklen_t tam_dest = sizeof(dest);

    ssize_t recibidos = recvfrom(
        desc_socket,
        men,
        TAM_MAX - 1,
        0,
        reinterpret_cast<sockaddr*>(&dest),
        &tam_dest
    );
    if (recibidos < 0) {
        std::perror("recvfrom");
        close(desc_socket);
        return errno;
    }

    men[recibidos] = '\0';
    std::cout << "Conectado... Mensaje recibido: " << men << "\n" << std::flush;

    const std::string bufer = "Saludos a todos desde el servidor";
    ssize_t enviados = sendto(
        desc_socket,
        bufer.c_str(),
        bufer.size() + 1,
        0,
        reinterpret_cast<const sockaddr*>(&dest),
        tam_dest
    );
    if (enviados < 0) {
        std::perror("sendto");
        close(desc_socket);
        return errno;
    }

    close(desc_socket);
    return 0;
}
