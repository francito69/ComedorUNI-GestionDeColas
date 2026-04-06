```mermaid
flowchart TD

START([INICIO]) --> A1

subgraph AUTENTICACION
A1[Login institucional] --> A2{Dominio valido?}
A2 -->|NO| ERR1([Acceso denegado])
A2 -->|SI| A3[Acceso al sistema]
end

subgraph COLA
B1[Ingresar a cola virtual] --> B2[Asignar posicion]
B2 --> B3[Mostrar posicion y tiempo estimado]
B3 --> B4[Evitar duplicados en cola]
end

subgraph GESTION
C1[Orden FIFO] --> C2[Esperar turno]
C2 --> C3["Actualizar posiciones\ncuando alguien sale o pierde turno"]
end

subgraph TURNOS
D1["Definir 10 turnos T1-T10"] --> D2[Liberar cupos por turno]
D2 --> D3[Asignar cupos a primeros de la cola]
D3 --> D4[Generar QR unico]
D4 --> D5[Notificar al estudiante]
end

subgraph CONFIRMACION
E1{Confirma en tiempo limite?} -->|SI| E2[Reservar turno]
E1 -->|NO| E3[Perder turno]
E3 --> E4[Acumular cupo perdido]
end

subgraph VALIDACION
F1[Escanear QR] --> F2[Validar identidad]
F2 --> F3[Permitir ingreso]
F3 --> F4[Marcar turno como usado]
end

subgraph CICLO
G1{Quedan turnos T1-T10?} -->|SI| D2
G1 -->|NO| G2[Fin de turnos]
end

subgraph CARRONA
H1[Calcular cupos perdidos acumulados] --> H2[Crear turno carrona]
H2 --> H3[Asignar por orden FIFO]
H3 --> H4[Generar QR carrona]
H4 --> H5[Notificar estudiantes]
end

subgraph CONF_CARRONA
I1{Confirma carrona?} -->|SI| I2[Reservar carrona]
I1 -->|NO| I3[Perder cupo]
end

subgraph VAL_CARRONA
J1[Escanear QR carrona] --> J2[Validar]
J2 --> J3[Marcar como usado]
end

J3 --> FIN1([FIN - Atendido])
I3 --> FIN2([FIN - No atendido])

A3 --> B1
B4 --> C1
C3 --> D1
D5 --> E1
E2 --> F1
F4 --> G1
E4 --> G1
G2 --> H1
H5 --> I1
I2 --> J1
```
