#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cctype>
#include <cerrno>
#include <csignal>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

namespace fs = std::filesystem;

constexpr const char* IP_DEFECTO = "192.168.10.1";
constexpr int PUERTO_DEFECTO = 3003;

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

bool parsear_tamano(const std::string& s, size_t& tam_out) {
    if (s.empty()) return false;
    for (unsigned char c : s) {
        if (!std::isdigit(c)) return false;
    }
    try {
        size_t idx = 0;
        unsigned long long val = std::stoull(s, &idx);
        if (idx != s.size()) return false;
        tam_out = static_cast<size_t>(val);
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

bool es_ipv4(const std::string& s) {
    in_addr addr{};
    return inet_aton(s.c_str(), &addr) != 0;
}

bool validar_permiso_escritura(const fs::path& dir_destino, const fs::path& archivo_destino, std::string& detalle) {
    std::error_code ec;
    if (!fs::exists(dir_destino, ec)) {
        if (!fs::create_directories(dir_destino, ec)) {
            detalle = "No se pudo crear el directorio destino: " + dir_destino.string();
            return false;
        }
    }

    if (access(dir_destino.c_str(), W_OK) != 0) {
        detalle = "Sin permiso de escritura en el directorio destino: " + dir_destino.string();
        return false;
    }

    if (fs::exists(archivo_destino, ec) && access(archivo_destino.c_str(), W_OK) != 0) {
        detalle = "Sin permiso de escritura sobre el archivo existente: " + archivo_destino.string();
        return false;
    }

    detalle = "Permiso de escritura verificado en " + archivo_destino.string();
    return true;
}

int main(int argc, char* argv[]) {
    std::signal(SIGPIPE, SIG_IGN);

    if (argc < 2) {
        std::cerr << "Uso: " << argv[0]
                  << " [IP_SERVIDOR] <archivo_a_copiar> [--puerto P] [--tcp|--udp] [--out dir_destino]\n";
        return 1;
    }

    std::string ip = IP_DEFECTO;
    std::string archivo;
    int puerto = PUERTO_DEFECTO;
    bool usar_tcp = true;
    fs::path dir_destino = "descargas";

    std::vector<std::string> posicionales;
    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--udp") {
            usar_tcp = false;
        } else if (arg == "--tcp") {
            usar_tcp = true;
        } else if (arg == "--puerto") {
            if (i + 1 >= argc) {
                std::cerr << "Falta el valor para --puerto\n";
                return 1;
            }
            if (!parsear_puerto(argv[++i], puerto)) {
                std::cerr << "Puerto invalido (debe ser 1..65535): " << argv[i] << "\n";
                return 1;
            }
        } else if (arg == "--out") {
            if (i + 1 >= argc) {
                std::cerr << "Falta el valor para --out\n";
                return 1;
            }
            dir_destino = argv[++i];
        } else if (arg[0] == '-') {
            std::cerr << "Opcion desconocida: " << arg << "\n";
            return 1;
        } else {
            posicionales.push_back(arg);
        }
    }

    if (posicionales.size() == 1) {
        archivo = posicionales[0];
    } else if (posicionales.size() >= 2) {
        if (es_ipv4(posicionales[0])) {
            ip = posicionales[0];
            archivo = posicionales[1];
        } else {
            archivo = posicionales[0];
            ip = posicionales[1];
        }
    } else {
        std::cerr << "Debe especificar el nombre del archivo a copiar.\n";
        return 1;
    }

    fs::path nombre_base = fs::path(archivo).filename();
    fs::path ruta_salida = dir_destino / nombre_base;

    std::string detalle_perm;
    bool tiene_escritura = validar_permiso_escritura(dir_destino, ruta_salida, detalle_perm);
    std::cout << "[Cliente P3] Validacion local: " << detalle_perm << "\n";

    std::string peticion = "GET " + archivo + " PERM_WRITE:" + (tiene_escritura ? "OK" : "DENIED") + "\n";

    int tipo_socket = usar_tcp ? SOCK_STREAM : SOCK_DGRAM;
    int sock = socket(AF_INET, tipo_socket, 0);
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
    if (inet_aton(ip.c_str(), &servidor.sin_addr) == 0) {
        std::cerr << "Direccion IP invalida: " << ip << "\n";
        close(sock);
        return 1;
    }

    std::string encabezado;
    std::string contenido;
    bool tiene_tam_esperado = false;
    size_t tam_esperado = 0;

    if (usar_tcp) {
        if (connect(sock, reinterpret_cast<const sockaddr*>(&servidor), sizeof(servidor)) < 0) {
            std::perror("connect");
            close(sock);
            return errno;
        }

        if (!enviar_todo_tcp(sock, peticion.c_str(), peticion.size())) {
            std::perror("send");
            close(sock);
            return errno;
        }

        // Leer encabezado hasta '\n' y acumular cualquier byte extra del cuerpo
        char buf[2048];
        bool header_leido = false;
        while (!header_leido) {
            ssize_t n = recv(sock, buf, sizeof(buf), 0);
            if (n < 0) {
                if (errno == EINTR) continue;
                std::perror("recv");
                break;
            }
            if (n == 0) break;
            std::string chunk(buf, static_cast<size_t>(n));
            size_t pos = chunk.find('\n');
            if (pos != std::string::npos) {
                encabezado += chunk.substr(0, pos);
                contenido += chunk.substr(pos + 1);
                header_leido = true;
            } else {
                encabezado += chunk;
            }
        }
        while (!encabezado.empty() && encabezado.back() == '\r') {
            encabezado.pop_back();
        }

        if (header_leido && encabezado.rfind("OK ", 0) == 0) {
            if (!parsear_tamano(encabezado.substr(3), tam_esperado)) {
                std::cerr << "Encabezado de tamano invalido del servidor: " << encabezado << "\n";
                close(sock);
                return 4;
            }
            tiene_tam_esperado = true;
            while (contenido.size() < tam_esperado) {
                ssize_t n = recv(sock, buf, sizeof(buf), 0);
                if (n < 0) {
                    if (errno == EINTR) continue;
                    std::perror("recv");
                    break;
                }
                if (n == 0) break;
                contenido.append(buf, static_cast<size_t>(n));
            }
            if (contenido.size() > tam_esperado) {
                contenido.resize(tam_esperado);
            }
        }
    } else {
        sockaddr_in origen{};
        socklen_t tam_origen = sizeof(origen);
        if (sendto(sock, peticion.c_str(), peticion.size(), 0,
                   reinterpret_cast<const sockaddr*>(&servidor), sizeof(servidor)) < 0) {
            std::perror("sendto");
            close(sock);
            return errno;
        }

        char buf[2048]{};
        ssize_t n = recvfrom(sock, buf, sizeof(buf) - 1, 0,
                             reinterpret_cast<sockaddr*>(&origen), &tam_origen);
        if (n <= 0) {
            std::perror("recvfrom");
            close(sock);
            return 1;
        }
        encabezado = std::string(buf, static_cast<size_t>(n));
        while (!encabezado.empty() && (encabezado.back() == '\n' || encabezado.back() == '\r')) {
            encabezado.pop_back();
        }

        if (encabezado.rfind("OK ", 0) == 0) {
            if (!parsear_tamano(encabezado.substr(3), tam_esperado)) {
                std::cerr << "Encabezado de tamano invalido del servidor: " << encabezado << "\n";
                close(sock);
                return 4;
            }
            tiene_tam_esperado = true;
            while (contenido.size() < tam_esperado) {
                ssize_t r = recvfrom(sock, buf, sizeof(buf), 0,
                                     reinterpret_cast<sockaddr*>(&origen), &tam_origen);
                if (r <= 0) {
                    if (r < 0 && errno == EINTR) continue;
                    if (r < 0) std::perror("recvfrom");
                    break;
                }
                contenido.append(buf, static_cast<size_t>(r));
            }
            if (contenido.size() > tam_esperado) {
                contenido.resize(tam_esperado);
            }
        }
    }

    close(sock);

    if (encabezado.rfind("OK ", 0) != 0) {
        std::cerr << "[Servidor] " << (encabezado.empty() ? "Sin respuesta del servidor" : encabezado) << "\n";
        return 2;
    }

    if (!tiene_tam_esperado || contenido.size() != tam_esperado) {
        std::cerr << "Transferencia incompleta: se esperaban " << tam_esperado
                  << " bytes, pero se recibieron " << contenido.size()
                  << " bytes. No se escribira archivo parcial.\n";
        return 4;
    }

    std::ofstream ofs(ruta_salida, std::ios::binary);
    if (!ofs) {
        std::cerr << "Error al escribir archivo destino: " << ruta_salida << "\n";
        return 3;
    }
    if (!contenido.empty()) {
        ofs.write(contenido.data(), static_cast<std::streamsize>(contenido.size()));
    }
    ofs.close();
    if (!ofs) {
        std::cerr << "Error al finalizar escritura del archivo destino: " << ruta_salida << "\n";
        return 3;
    }

    std::cout << "[Cliente P3] Archivo recibido (" << contenido.size()
              << " bytes) y guardado en: " << ruta_salida << "\n";
    return 0;
}
