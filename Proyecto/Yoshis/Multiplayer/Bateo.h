#pragma once
#include "Messages.h"
#include "Model.h"
#include "Shader.h"
#include <glm/gtc/matrix_transform.hpp>
#include <glm/gtc/type_ptr.hpp>

struct Bates {
    Model *bateStel, *bateAl, *bateMadera, *bateHmmm;
};

inline void dibujarBates(GLint modelLoc, Shader& shader, const glm::mat4 manos[2],
                         const EstadoPelota& juego, const Bates& bates) {
    Model* modelos[] = {bates.bateStel, bates.bateAl, bates.bateMadera, bates.bateHmmm};
    for (int i=0; i<4; ++i) {
        glm::mat4 modelo(1.0f);
        if (juego.bate[0] == i) modelo = manos[0];
        else if (juego.bate[1] == i) modelo = manos[1];
        else {
            const auto& p = juego.bates[i];
            modelo = glm::translate(modelo, glm::vec3(p.x,p.y,p.z));
            modelo = glm::rotate(modelo, glm::radians(90.0f), glm::vec3(1,0,0));
        }
        glUniformMatrix4fv(modelLoc, 1, GL_FALSE, glm::value_ptr(modelo));
        modelos[i]->Draw(shader);
    }
}
