// --- Librerias ---
#include <stdint.h>
#include <stdbool.h>
#include "inc/hw_ints.h"
#include "inc/hw_memmap.h"
#include "inc/hw_types.h"
#include "driverlib/debug.h"
#include "driverlib/gpio.h"
#include "driverlib/pin_map.h"
#include "driverlib/sysctl.h"
#include "driverlib/pwm.h"
#include "driverlib/uart.h"
#include "utils/uartstdio.c"

// --- Constantes ---
#define ABS(x) ((x) < 0 ? -(x) : (x))

#define PWM_MIN 20000
#define PWM_ARRANQUE 23200

// --- Variables globales ---
uint32_t ui32SysClock;
char data[100];

float Kp_x = 105.0;
float Ki_x = 0.4;
float Kd_x = 165.0;
int integral_x = 0;
int prev_error_x = 0;

// --- Extraccion de telemetria ---
bool extraer_error_x(const char *str, int *val_x)
{
    int i = 0;
    int signo = 1;
    int temp = 0;

    while (str[i] != '\0')
    {
        if (str[i] == '-' || (str[i] >= '0' && str[i] <= '9'))
        {
            if (str[i] == '-')
            {
                signo = -1;
                i++;
            }
            if (str[i] < '0' || str[i] > '9')
                return false;

            while (str[i] >= '0' && str[i] <= '9')
            {
                temp = (temp * 10) + (str[i] - '0');
                i++;
            }
            *val_x = temp * signo;
            return true;
        }
        i++;
    }
    return false;
}

// --- Calculo de PWM ---
uint32_t calcular_pwm_efectivo(int velocidad, uint8_t motor_idx)
{
    static uint8_t impulso_arranque[4] = {0, 0, 0, 0};
    static int8_t dir_anterior[4] = {0, 0, 0, 0};

    if (velocidad == 0)
    {
        impulso_arranque[motor_idx] = 0;
        dir_anterior[motor_idx] = 0;
        return 1;
    }

    int8_t dir_actual = (velocidad > 0) ? 1 : -1;
    if (dir_actual != dir_anterior[motor_idx])
    {
        impulso_arranque[motor_idx] = 0;
        dir_anterior[motor_idx] = dir_actual;
    }

    uint32_t pwm = (uint32_t)(PWM_MIN + ABS(velocidad));

    if (impulso_arranque[motor_idx] < 1)
    {
        impulso_arranque[motor_idx]++;
        if (pwm < PWM_ARRANQUE)
            pwm = PWM_ARRANQUE;
    }

    if (pwm > 59999)
        pwm = 59999;

    return pwm;
}

// --- Manejo de errores ---
#ifdef DEBUG
void error(char *pcFilename, uint32_t ui32Line)
{
    while (1)
        ;
}
#endif

// --- Control de motores ---
void set_motor_speed(int v_m1, int v_m2, int v_m3, int v_m4)
{
    // Motor 1
    if (v_m1 >= 0)
    {
        GPIOPinWrite(GPIO_PORTF_BASE, 0x0C, 0x04); // 0x0C 0000 1100 PF2, PF3 | 0x04 0000 0100 PF2
        PWMPulseWidthSet(PWM0_BASE, PWM_OUT_1, calcular_pwm_efectivo(v_m1, 0));
    }
    else
    {
        GPIOPinWrite(GPIO_PORTF_BASE, 0x0C, 0x08); // 0x0C 0000 1100 PF2, PF3 | 0x08 0000 1000 PF3
        PWMPulseWidthSet(PWM0_BASE, PWM_OUT_1, calcular_pwm_efectivo(v_m1, 0));
    }

    // Motor 2
    if (v_m2 >= 0)
    {
        GPIOPinWrite(GPIO_PORTL_BASE, 0x30, 0x20); // 0x30 0011 0000 PL4, PL5 | 0x20 0010 0000 PL5
        PWMPulseWidthSet(PWM0_BASE, PWM_OUT_4, calcular_pwm_efectivo(v_m2, 1));
    }
    else
    {
        GPIOPinWrite(GPIO_PORTL_BASE, 0x30, 0x10); // 0x30 0011 0000 PL4, PL5 | 0x10 0001 0000 PL4
        PWMPulseWidthSet(PWM0_BASE, PWM_OUT_4, calcular_pwm_efectivo(v_m2, 1));
    }

    // Motor 3
    if (v_m3 >= 0)
    {
        GPIOPinWrite(GPIO_PORTM_BASE, 0x03, 0x01); // 0x03 0000 0011 PM0, PM1 | 0x01 0000 0001 PM0
        PWMPulseWidthSet(PWM0_BASE, PWM_OUT_6, calcular_pwm_efectivo(v_m3, 2));
    }
    else
    {
        GPIOPinWrite(GPIO_PORTM_BASE, 0x03, 0x02); // 0x03 0000 0011 PM0, PM1 | 0x02 0000 0010 PM1
        PWMPulseWidthSet(PWM0_BASE, PWM_OUT_6, calcular_pwm_efectivo(v_m3, 2));
    }

    // Motor 4
    if (v_m4 >= 0)
    {
        GPIOPinWrite(GPIO_PORTK_BASE, 0x03, 0x01); // 0x03 0000 0011 PK0, PK1 | 0x01 0000 0001 PK0
        PWMPulseWidthSet(PWM0_BASE, PWM_OUT_7, calcular_pwm_efectivo(v_m4, 3));
    }
    else
    {
        GPIOPinWrite(GPIO_PORTK_BASE, 0x03, 0x02); // 0x03 0000 0011 PK0, PK1 | 0x02 0000 0010 PK1
        PWMPulseWidthSet(PWM0_BASE, PWM_OUT_7, calcular_pwm_efectivo(v_m4, 3));
    }
}

// --- Programa principal ---
int main(void)
{
    // Reloj y perifericos
    IntMasterDisable();

    ui32SysClock = SysCtlClockFreqSet((SYSCTL_XTAL_25MHZ |
                                       SYSCTL_OSC_MAIN |
                                       SYSCTL_USE_PLL |
                                       SYSCTL_CFG_VCO_480),
                                      120000000);

    SysCtlPeripheralEnable(SYSCTL_PERIPH_UART0);
    SysCtlPeripheralEnable(SYSCTL_PERIPH_PWM0);
    SysCtlPeripheralEnable(SYSCTL_PERIPH_GPIOA);
    SysCtlPeripheralEnable(SYSCTL_PERIPH_GPIOF);
    SysCtlPeripheralEnable(SYSCTL_PERIPH_GPIOG);
    SysCtlPeripheralEnable(SYSCTL_PERIPH_GPIOL);
    SysCtlPeripheralEnable(SYSCTL_PERIPH_GPIOK);
    SysCtlPeripheralEnable(SYSCTL_PERIPH_GPIOM);
    SysCtlPeripheralEnable(SYSCTL_PERIPH_GPION);

    while (!SysCtlPeripheralReady(SYSCTL_PERIPH_GPION))
    {
    }

    // Configuracion de LEDs y UART
    GPIOPinTypeGPIOOutput(GPIO_PORTN_BASE, 0x03); // 0x03 0000 0011 PN0, PN1
    GPIOPinWrite(GPIO_PORTN_BASE, 0x03, 0x00);    // 0x03 0000 0011 PN0, PN1 | 0x00 0000 0000 ninguno

    GPIOPinConfigure(GPIO_PA0_U0RX);
    GPIOPinConfigure(GPIO_PA1_U0TX);
    GPIOPinTypeUART(GPIO_PORTA_BASE, 0x03); // 0x03 0000 0011 PA0, PA1
    UARTStdioConfig(0, 115200, 120000000);

    // Configuracion de pines de motores
    GPIOPinConfigure(GPIO_PF1_M0PWM1);
    GPIOPinTypePWM(GPIO_PORTF_BASE, 0x02); // 0x02 0000 0010 PF1
    GPIOPinConfigure(GPIO_PG0_M0PWM4);
    GPIOPinTypePWM(GPIO_PORTG_BASE, 0x01); // 0x01 0000 0001 PG0
    GPIOPinConfigure(GPIO_PK4_M0PWM6);
    GPIOPinConfigure(GPIO_PK5_M0PWM7);
    GPIOPinTypePWM(GPIO_PORTK_BASE, 0x30); // 0x30 0011 0000 PK4, PK5

    GPIOPinTypeGPIOOutput(GPIO_PORTF_BASE, 0x0C); // 0x0C 0000 1100 PF2, PF3
    GPIOPinTypeGPIOOutput(GPIO_PORTL_BASE, 0x30); // 0x30 0011 0000 PL4, PL5
    GPIOPinTypeGPIOOutput(GPIO_PORTM_BASE, 0x03); // 0x03 0000 0011 PM0, PM1
    GPIOPinTypeGPIOOutput(GPIO_PORTK_BASE, 0x03); // 0x03 0000 0011 PK0, PK1

    // Configuracion de PWM
    PWMGenConfigure(PWM0_BASE, PWM_GEN_0, PWM_GEN_MODE_DOWN | PWM_GEN_MODE_NO_SYNC);
    PWMGenConfigure(PWM0_BASE, PWM_GEN_2, PWM_GEN_MODE_DOWN | PWM_GEN_MODE_NO_SYNC);
    PWMGenConfigure(PWM0_BASE, PWM_GEN_3, PWM_GEN_MODE_DOWN | PWM_GEN_MODE_NO_SYNC);

    PWMGenPeriodSet(PWM0_BASE, PWM_GEN_0, 60000);
    PWMGenPeriodSet(PWM0_BASE, PWM_GEN_2, 60000);
    PWMGenPeriodSet(PWM0_BASE, PWM_GEN_3, 60000);

    PWMGenEnable(PWM0_BASE, PWM_GEN_0);
    PWMGenEnable(PWM0_BASE, PWM_GEN_2);
    PWMGenEnable(PWM0_BASE, PWM_GEN_3);

    PWMOutputState(PWM0_BASE, (PWM_OUT_1_BIT | PWM_OUT_4_BIT | PWM_OUT_6_BIT | PWM_OUT_7_BIT), true);

    // Estado inicial
    set_motor_speed(0, 0, 0, 0);
    IntMasterEnable();
    UARTprintf("TIVA C LISTA: SEGUIDOR ROTACIONAL ACTIVO\n");

    // Bucle principal
    while (1)
    {
        if (UARTCharsAvail(UART0_BASE))
        {
            UARTgets(data, 100);

            if (data[0] == 'X' && data[1] == ':')
            {
                int err_x = 0;

                if (extraer_error_x(data, &err_x))
                {
                    // Indicador de recepcion
                    uint32_t led_estado = GPIOPinRead(GPIO_PORTN_BASE, 0x01); // 0x01 0000 0001 PN0
                    GPIOPinWrite(GPIO_PORTN_BASE, 0x01, led_estado ^ 0x01);   // 0x01 0000 0001 PN0

                    // Control PID rotacional
                    int error_x = err_x;
                    int vel_x = 0;

                    if (ABS(error_x) < 6)
                    {
                        error_x = 0;
                        integral_x = 0;
                    }
                    else
                    {
                        integral_x += error_x;
                        if (integral_x > 350)
                            integral_x = 350;
                        if (integral_x < -350)
                            integral_x = -350;

                        int deriv_x = error_x - prev_error_x;
                        vel_x = (int)((Kp_x * error_x) + (Ki_x * integral_x) + (Kd_x * deriv_x));
                    }
                    prev_error_x = error_x;

                    // Cinematica de giro
                    set_motor_speed(vel_x, -vel_x, vel_x, -vel_x);
                }
            }
        }
    }
}