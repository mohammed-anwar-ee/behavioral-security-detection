/*
 * PIC16F877A - LED Control with UART Confirmation
 *
 * Flow:
 * 1. Receive hex code from Arduino
 * 2. Control LEDs based on hex code
 * 3. Send SAME hex code BACK to Arduino (confirmation)
 *
 * Connections:
 * Pin 26 (RC7/RX) ← Arduino Pin 2 (TX)
 * Pin 25 (RC6/TX) → Arduino Pin 3 (RX)
 *
 * Pin 19 (RD0) → LED1 (Yellow) via 330Ω
 * Pin 20 (RD1) → LED2 (Blue) via 330Ω
 * Pin 21 (RD2) → LED3 (Green) via 330Ω
 * Pin 22 (RD3) → LED4 (Red) via 330Ω
 *
 * Emotion Mapping:
 * 0x01 = Happiness → LED1 (Yellow)
 * 0x02 = Sadness   → LED2 (Blue)
 * 0x04 = Anger     → LED3 (Green)
 * 0x08 = Surprise  → LED4 (Red)
 * 0x05 = Fear      → LED1 + LED3
 * 0x0A = Disgust   → LED2 + LED4
 * 0x0F = Neutral   → All LEDs
 * 0x00 = All OFF
 */

#pragma config FOSC = HS
#pragma config WDTE = OFF
#pragma config PWRTE = ON
#pragma config BOREN = ON
#pragma config LVP = OFF
#pragma config CPD = OFF
#pragma config WRT = OFF
#pragma config CP = OFF

#include <xc.h>
#define _XTAL_FREQ 8000000

// Function prototypes
void init_system(void);
void uart_init(void);
unsigned char uart_receive_char(void);
void uart_send_char(unsigned char data);
void control_leds(unsigned char hex_code);
void startup_blink(void);

void main(void) {
    init_system();
    startup_blink();

    unsigned char received_emotion;

    while(1) {
        // Check if data received from Arduino
        if(PIR1bits.RCIF == 1) {
            // STEP 1: Receive emotion hex code
            received_emotion = uart_receive_char();

            // STEP 2: Control LEDs
            control_leds(received_emotion);

            // Small delay to ensure LEDs are set
            __delay_ms(50);

            // STEP 3: Send BACK to Arduino (confirmation)
            uart_send_char(received_emotion);

            // Brief LED flash to indicate transmission
            PORTD = 0x0F;  // All on briefly
            __delay_ms(50);
            control_leds(received_emotion);  // Back to correct pattern
        }
    }
}

void init_system(void) {
    // Configure PORTD as output (LEDs)
    TRISD = 0x00;
    PORTD = 0x00;

    // Initialize UART
    uart_init();
}

void uart_init(void) {
    // UART for 9600 baud at 8MHz
    // SPBRG = (Fosc / (64 * BaudRate)) - 1
    // SPBRG = (8000000 / (64 * 9600)) - 1 = 12
    SPBRG = 12;

    // Transmit configuration
    TXSTAbits.TXEN = 1;   // Enable transmitter
    TXSTAbits.BRGH = 0;   // Low speed mode

    // Receive configuration
    RCSTAbits.SPEN = 1;   // Enable serial port
    RCSTAbits.CREN = 1;   // Enable continuous receive

    // Pin configuration
    TRISCbits.TRISC6 = 0; // TX as output
    TRISCbits.TRISC7 = 1; // RX as input
}

unsigned char uart_receive_char(void) {
    // Wait for data
    while(PIR1bits.RCIF == 0);

    // Error checking - Overrun error
    if(RCSTAbits.OERR) {
        RCSTAbits.CREN = 0;
        RCSTAbits.CREN = 1;
    }

    // Error checking - Framing error
    if(RCSTAbits.FERR) {
        unsigned char dummy = RCREG;
    }

    return RCREG;
}

void uart_send_char(unsigned char data) {
    // Wait for transmit buffer to be empty
    while(!TXSTAbits.TRMT);

    // Send data
    TXREG = data;
}

void control_leds(unsigned char hex_code) {
    // Map hex code directly to PORTD
    // Bit 0 (RD0) = LED1 (Yellow)
    // Bit 1 (RD1) = LED2 (Blue)
    // Bit 2 (RD2) = LED3 (Green)
    // Bit 3 (RD3) = LED4 (Red)

    PORTD = hex_code & 0x0F;  // Only use lower 4 bits
}

void startup_blink(void) {
    // Blink all LEDs 3 times to show PIC is running
    for(unsigned char i = 0; i < 3; i++) {
        PORTD = 0x0F;  // All on
        __delay_ms(200);
        PORTD = 0x00;  // All off
        __delay_ms(200);
    }
}
