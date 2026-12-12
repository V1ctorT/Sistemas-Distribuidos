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

constexpr const char* IP_DEFECTO = "192.168.10.1";
constexpr int PUERTO_DEFECTO = 3002;
constexpr size_t TAM_MAX = 4096;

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

bool enviar_todo_tcp(int sock, const char* data, size_t len) {
    size_t enviado = 0;
    while (enviado < len) {
        ssize_t n = send(sock, data + enviado, len - enviado, 0);
        if (n < 0) {
            if (errno == EINTR) continue;
            return false;
        }
        if (n == 0) return false;
        enviado += static_cast<size_t>(n);
    }
    return true;
}

bool recibir_linea_tcp(int sock, std::string& linea, size_t max_len = TAM_MAX) {
    linea.clear();
    char ch = 0;
    while (linea.size() < max_len) {
        ssize_t n = recv(sock, &ch, 1, 0);
        if (n < 0) {
            if (errno == EINTR) continue;
            return false;
        }
        if (n == 0) {
            return false;  // EOF prematuro sin '\n'
        }
        if (ch == '\n') {
            while (!linea.empty() && linea.back() == '\r') {
                linea.pop_back();
            }
            return true;
        }
        linea.push_back(ch);
    }
    return false;
}

bool enviar_peticion_udp(const std::string& ip, int puerto, const std::string& mensaje, std::string& respuesta) {
    int sock = socket(AF_INET, SOCK_DGRAM, 0);
    if (sock < 0) {
        std::perror("socket");
        return false;
    }

    timeval tv{5, 0};
    if (setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv)) < 0) {
        std::perror("setsockopt(SO_RCVTIMEO)");
    }

    sockaddr_in servidor{};
    servidor.sin_family = AF_INET;
    servidor.sin_port = htons(static_cast<uint16_t>(puerto));
    if (inet_aton(ip.c_str(), &servidor.sin_addr) == 0) {
        std::cerr << "Direccion IP invalida: " << ip << "\n";
        close(sock);
        return false;
    }

    ssize_t enviados = sendto(
        sock,
        mensaje.c_str(),
        mensaje.size() + 1,
        0,
        reinterpret_cast<const sockaddr*>(&servidor),
        sizeof(servidor)
    );
    if (enviados < 0) {
        std::perror("sendto");
        close(sock);
        return false;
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
        close(sock);
        return false;
    }

    buffer[recibidos] = '\0';
    respuesta = buffer;
    close(sock);
    return true;
}

bool enviar_peticion_tcp(const std::string& ip, int puerto, const std::string& mensaje, std::string& respuesta) {
    int sock = socket(AF_INET, SOCK_STREAM, 0);
    if (sock < 0) {
        std::perror("socket");
        return false;
    }

    timeval tv{5, 0};
    if (setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv)) < 0) {
        std::perror("setsockopt(SO_RCVTIMEO)");
    }

    sockaddr_in servidor{};
    servidor.sin_family = AF_INET;
    servidor.sin_port = htons(static_cast<uint16_t>(puerto));
    if (inet_aton(ip.c_str(), &servidor.sin_addr) == 0) {
        std::cerr << "Direccion IP invalida: " << ip << "\n";
        close(sock);
        return false;
    }

    if (connect(sock, reinterpret_cast<const sockaddr*>(&servidor), sizeof(servidor)) < 0) {
        std::perror("connect");
        close(sock);
        return false;
    }

    std::string payload = mensaje + "\n";
    if (!enviar_todo_tcp(sock, payload.c_str(), payload.size())) {
        std::perror("send");
        close(sock);
        return false;
    }

    if (!recibir_linea_tcp(sock, respuesta)) {
        std::cerr << "Error o EOF prematuro al recibir respuesta del servidor\n";
        close(sock);
        return false;
    }

    close(sock);
    return true;
}

int main(int argc, char* argv[]) {
    std::signal(SIGPIPE, SIG_IGN);

    std::string ip = IP_DEFECTO;
    int puerto = PUERTO_DEFECTO;
    bool usar_tcp = false;
    std::string op_cli;
    std::string nums_cli;

    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--tcp") {
            usar_tcp = true;
        } else if (arg == "--udp") {
            usar_tcp = false;
        } else if (arg == "--puerto") {
            if (i + 1 >= argc) {
                std::cerr << "Falta el valor para --puerto\n";
                return 1;
            }
            if (!parsear_puerto(argv[++i], puerto)) {
                std::cerr << "Puerto invalido (debe ser 1..65535): " << argv[i] << "\n";
                return 1;
            }
        } else if (arg == "--op") {
            if (i + 1 >= argc) {
                std::cerr << "Falta el valor para --op\n";
                return 1;
            }
            op_cli = argv[++i];
        } else if (arg == "--nums") {
            if (i + 1 >= argc) {
                std::cerr << "Falta el valor para --nums\n";
                return 1;
            }
            nums_cli = argv[++i];
        } else if (arg[0] == '-') {
            std::cerr << "Opcion desconocida: " << arg << "\n";
            return 1;
        } else {
            ip = arg;
        }
    }

    auto enviar = [&](const std::string& msg, std::string& resp) {
        return usar_tcp ? enviar_peticion_tcp(ip, puerto, msg, resp)
                        : enviar_peticion_udp(ip, puerto, msg, resp);
    };

    if (!op_cli.empty() && !nums_cli.empty()) {
        std::string respuesta;
        if (!enviar(op_cli + " " + nums_cli, respuesta)) {
            return 1;
        }
        std::cout << respuesta << "\n";
        return (respuesta.rfind("ERROR", 0) == 0) ? 2 : 0;
    }

    std::cout << "=== Calculadora Distribuida (" << (usar_tcp ? "TCP" : "UDP")
              << " -> " << ip << ":" << puerto << ") ===\n";

    while (true) {
        std::cout << "\nSeleccione operacion:\n"
                  << "  1. Suma\n"
                  << "  2. Resta\n"
                  << "  3. Multiplicacion\n"
                  << "  4. Division\n"
                  << "  0. Salir\n"
                  << "Opcion: " << std::flush;

        std::string opcion_str;
        if (!std::getline(std::cin, opcion_str)) {
            break;
        }
        if (opcion_str == "0") {
            break;
        }

        std::string op;
        if (opcion_str == "1") op = "suma";
        else if (opcion_str == "2") op = "resta";
        else if (opcion_str == "3") op = "multiplicacion";
        else if (opcion_str == "4") op = "division";
        else {
            std::cout << "Opcion invalida.\n";
            continue;
        }

        std::cout << "Ingrese la serie de numeros separados por espacio: " << std::flush;
        std::string nums;
        if (!std::getline(std::cin, nums) || nums.empty()) {
            std::cout << "Entrada vacia.\n";
            continue;
        }

        std::string respuesta;
        if (enviar(op + " " + nums, respuesta)) {
            std::cout << "Respuesta del servidor: " << respuesta << "\n";
        } else {
            std::cout << "No se pudo comunicar con el servidor.\n";
        }
    }

    return 0;
}
