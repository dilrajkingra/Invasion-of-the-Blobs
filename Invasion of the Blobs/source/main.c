// 17-spio-mcp3008-distribute was used as the basis upon which the code was edited
// URL: https://d2l.ucalgary.ca/d2l/le/content/647977/viewContent/6964851/View

#include <unistd.h>
#include <stdio.h>
#include "uart.h"

// gpio register defs
#define GPIO_BASE 0xFE200000
#define GPIO_PUP_PDN_CNTRL_REG0 57


// SPI0 registers and pins
#define SPI0_BASE   0xfe204000
#define SPI_CS      0
#define SPI_FIFO    1
#define SPI_CLK     2
#define SPI_DLEN    3
#define SPI_LTOH    4
#define SPI_DC      5

// system timer regiseters
#define TIMER_BASE 0xFE003000
#define CLO     1
#define CHI     2

// gpio pins for SPI on port A
#define CE1     7
#define CE0     8
#define MISO    9
#define MOSI    10
#define SCLK    11


unsigned long getSystemTimerCounter() {
    // from  https://embedded-xinu.readthedocs.io/en/latest/arm/rpi/BCM2835-System-Timer.html
    volatile unsigned int *timer = (unsigned int *)TIMER_BASE;
    unsigned int h=-1, l;
    
    // we must read MMIO area as two separate 32 bit reads
    h = timer[CHI];
    l = timer[CLO];

    // we have to repeat it if high word changed during read
    //   - low low counter rolled over
    if ( h != timer[CHI] ) {
        h = timer[CHI];
        l = timer[CLO];
     }
    // compose long int value
    return ((unsigned long) h << 32) | (unsigned long)l;
}


void delay( unsigned int t ) {
    long tEnd = 1000 * t + getSystemTimerCounter();
    
    while( getSystemTimerCounter() < tEnd )
        asm volatile( "nop" );
    
}




// convert unsigned int into character string in base 16
void xtoa( unsigned int n, char *s, int size ) {
    int i;

    // start with null termination - we are interting things backwards
    s[0] = 0;

    // insert the digits starting with least significant
    i = 1;      // start after the null termination
    do {
        int lsdigit = n % 16;
        if ( lsdigit < 10 )
            s[i++] = lsdigit % 10 + '0';
        else
            s[i++] = lsdigit-10 + 'a';
        n /= 16;
    } while( n != 0  && i < size );

    // reverse string
    char temp;
    i--;
    for( int j = 0; j < i; j++ ) {
        temp = s[j];
        s[j] = s[i];
        s[i--] = temp;
    }
}


void itoc( int n, char *s, int size ) {
    int nabs;
    int i;

    // convert the absolute value of the integer
    if ( n < 0 ) nabs = -n;
    else nabs = n;
    
    // start with null termination - we are interting things backwards
    s[0] = 0;

    // insert the digits starting with least significant
    i = 1;      // start after the null termination
    do {
        s[i++] = nabs % 10 + '0';
        nabs /= 10;
    } while( nabs != 0  && i < size );

    // - at end if necessary
    if ( n < 0 && i < size )
        s[i++] = '-';
        
    // reverse string
    char temp;
    i--;
    for( int j = 0; j < i; j++ ) {
        temp = s[j];
        s[j] = s[i];
        s[i--] = temp;
    }
}



void initSPIPins() {
    volatile unsigned int *gpio = (unsigned int *) GPIO_BASE;
    
    // deactivate pull-ups/dns for SPI pins
    gpio[GPIO_PUP_PDN_CNTRL_REG0 + MOSI/16] &= ~(0b11 << (2*(MOSI % 16)));      // clear pull-up-down (no resistor)
    gpio[GPIO_PUP_PDN_CNTRL_REG0 + MISO/16] &= ~(0b11 << (2*(MISO % 16)));      // clear pull-up-down (no resistor)
    gpio[GPIO_PUP_PDN_CNTRL_REG0 + CE0 /16] &= ~(0b11 << (2*(CE0  % 16)));      // clear pull-up-down (no resistor)
    gpio[GPIO_PUP_PDN_CNTRL_REG0 + CE1 /16] &= ~(0b11 << (2*(CE1  % 16)));      // clear pull-up-down (no resistor)
    gpio[GPIO_PUP_PDN_CNTRL_REG0 + SCLK/16] &= ~(0b11 << (2*(SCLK % 16)));      // clear pull-up-down (no resistor)


    // init SPI pin functions
    gpio[MOSI/10] &= ~(0b111 << (3*(MOSI % 10)));         // clear function select bits (input)
    gpio[MOSI/10] |=   0b100 << (3*(MOSI % 10)) ;         // function select bits to ALT0
    
    gpio[MISO/10] &= ~(0b111 << (3*(MISO % 10)));         // clear function select bits (input)
    gpio[MISO/10] |=   0b100 << (3*(MISO % 10)) ;         // function select bits to ALT0
    
    gpio[CE0 /10] &= ~(0b111 << (3*(CE0  % 10)));         // clear function select bits (input)
    gpio[CE0 /10] |=   0b100 << (3*(CE0  % 10)) ;         // function select bits to ALT0

    gpio[CE1 /10] &= ~(0b111 << (3*(CE1  % 10)));         // clear function select bits (input)
    gpio[CE1 /10] |=   0b100 << (3*(CE1  % 10)) ;         // function select bits to ALT0

    gpio[SCLK/10] &= ~(0b111 << (3*(SCLK % 10)));         // clear function select bits (input)
    gpio[SCLK/10] |=   0b100 << (3*(SCLK % 10)) ;         // function select bits to ALT0
    
}

void spiFrequency( unsigned int frequency ) {
    volatile unsigned int *spi0 = (unsigned int *) SPI0_BASE;

    spi0[ SPI_CLK ] = ( 500000000 / frequency ) & ~0b1;

}

void spiConfig( unsigned int cpol, unsigned int cpha, unsigned int cspol0, unsigned int cspol1, unsigned int cspol ) {
    volatile unsigned int *spi0 = (unsigned int *) SPI0_BASE;

    spi0[ SPI_CS ] =    (cpol   <<  3) |    // clock polarity bit
                        (cpha   <<  2) |    // clock phase bit
                        (cspol <<  6) |     // chip select polarity bit
                        (cspol0 << 21) |    // chip select polarity 0 bit
                        (cspol1 << 22);     // chip select polarity 1 bit
}



void spiCESelect( unsigned int ceNumber ) {
    volatile unsigned int *spi0 = (unsigned int *) SPI0_BASE;

    // check range of ceNumber
    if ( ceNumber < 0 ) ceNumber = 0;
    if ( ceNumber > 2 ) ceNumber = 2;

    spi0[ SPI_CS ] &= ~0b11;        // clear chip select bit
    spi0[ SPI_CS ] |= ceNumber;     // set the chip enable number bits
}




void spiTransfer( unsigned char sendBuff[], unsigned char recvBuff[], unsigned int length ) {
    volatile unsigned int *spi0 = (unsigned int *) SPI0_BASE;

    // clear transmit and receive FIFOs
    spi0[ SPI_CS ] |= 0b11 << 4;

    // set transfer active bit
    spi0[ SPI_CS ] |= 1 << 7;
    
    // send/receive two bytes
    for( int i = 0; i < length; i++ ) {
        // poll TXD bit - while low there is no room to write another byte
        while ( (spi0[ SPI_CS ] & (1 << 18)) == 0 )
            asm volatile( "nop" );
        spi0[ SPI_FIFO ] = sendBuff[i];
        
        // poll RXD bit - while low the FIFO is empty, nothing to read
        while ( (spi0[ SPI_CS ] & (1 << 17)) == 0 )
            asm volatile( "nop" );
        recvBuff[i] = spi0[ SPI_FIFO ];
    }
    
    // poll DONE bit until it goes high
    while ( (spi0[ SPI_CS ] & (1 << 16)) == 0 )
        asm volatile( "nop" );

    // clear transfer active bit
    spi0[ SPI_CS ] &= ~(1 << 7);
}




// MCP23S08
#define MCP23S08_IODIR  0x0
#define MCP23S08_IPOL   0x1
#define MCP23S08_GPPU   0x6
#define MCP23S08_GPIO   0x9
#define MCP23S08_OLAT   0xa

#define MCP23S08_READ  0x01
#define MCP23S08_WRITE  0x00
#define MCP23S08_CONTROL  0x40


unsigned char readRegisterMCP23S08( unsigned char reg ) {
    unsigned char spiSendBuffer[32];
    unsigned char spiRecvBuffer[32];

    spiSendBuffer[0] = MCP23S08_CONTROL | MCP23S08_READ;        // control bit pattern for MCP23S08 and set read bit
    spiSendBuffer[1] = reg;                                     // register number
    spiSendBuffer[2] = 0x00;                                    // padding for spi transfer
    spiTransfer( spiSendBuffer, spiRecvBuffer, 3 );
    return spiRecvBuffer[2];
}


// writeRegisterMCP23S08 function
void writeRegisterMCP23S08( unsigned char reg, unsigned char value ) {
    // buffer to hold outgoing SPI bytes
    unsigned char spiSendBuffer[3];
    // buffer to recieve incoming SPI bytes 
    unsigned char spiRecvBuffer[3];

    // byte 0: control byte used to select device and specify its operation
    spiSendBuffer[0] = MCP23S08_CONTROL | MCP23S08_WRITE; // For write
    // byte 1: which register to write to
    spiSendBuffer[1] = reg;
    // byte 2: actual data of the register
    spiSendBuffer[2] = value;

    // send the 3 bytes via SPI and recieve 3 back
    spiTransfer(spiSendBuffer, spiRecvBuffer, 3);
}



// mcp3008 convert function
int mcp3008Convert( unsigned int chan ) {
    // buffer to hold outgoing SPI bytes
    unsigned char spiSendBuffer[3];
    // buffer to recieve incoming SPI bytes 
    unsigned char spiRecvBuffer[3];

    // byte 0: start bit (0x01)
    spiSendBuffer[0] = 0x01;

    // byte 1: configuration byte
    // 0x08 sets single-ended mode (vs differential)
    // OR with the 3-bit channel (0–7)
    // shift left 4 bits because MCP3008 expects it this way
    spiSendBuffer[1] = (0x08 | (chan & 0x07)) << 4;

    // byte 2: dummy byte to clock out result
    spiSendBuffer[2] = 0x00;

    // send the 3 bytes via SPI and recieve 3 back
    spiTransfer(spiSendBuffer, spiRecvBuffer, 3);

    // extract 10-bit ADC result
    // top 2 bits come from bits 0 and 1 of byte 1
    // remaining 8 bits come from byte 2
    int result = ((spiRecvBuffer[1] & 0x03) << 8) | spiRecvBuffer[2];
    return result;
}

int main() {
    // unsigned char spiSendBuffer[32];
    // unsigned char spiRecvBuffer[32];
    char printBuffer[256];

    uart_puts( "\n----------------------------------------\n\nWelcome\n\n" );

    initSPIPins();
    spiConfig( 0, 0, 0, 0, 0 );
    spiFrequency( 1000000 );
    uart_puts( "SPI init done\n" );

    // set up MCP23S08
    // use CE 1
    spiCESelect( 1 );
    // bits 5:0 for switch input
    writeRegisterMCP23S08( MCP23S08_IODIR, 0x3f );
    // no pull-ups
    writeRegisterMCP23S08( MCP23S08_GPPU, 0x00 );

    while ( 1 ) {
        // set CE for MCP3008 (A/D converter)
        spiCESelect( 0 );
        delay(1);

        int x_axis = mcp3008Convert( 0 );
        int y_axis = mcp3008Convert( 1 );
        int button = mcp3008Convert( 7 );
        // read_joystick(&v0, &v1, &v7);

        // set CE for MCP23S08 (GPIO expander)
        spiCESelect( 1 );
        // read GPIO register to get switch states
        int pins = readRegisterMCP23S08( MCP23S08_GPIO );

        int a = (pins & 0b00000001) ? 1 : 0;
        int b = (pins & 0b00000010) ? 1 : 0;
        int x = (pins & 0b00000100) ? 1 : 0;
        int y = (pins & 0b00001000) ? 1 : 0;  
        int start = (pins & 0b00010000) ? 1 : 0; 
        int select = (pins & 0b00100000) ? 1 : 0;

        // initialize joy stick movement x-axis 'joy_x'
        uart_puts("{'joy_x':");
        // convert value to string
        itoc(y_axis, printBuffer, 256);
        // send converted value
        uart_puts(printBuffer);

        // initialize joy stick movement y-axis 'joy_y'
        uart_puts(",'joy_y':");
        itoc(x_axis, printBuffer, 4);
        uart_puts(printBuffer);

        // initialize joy stick button 'joy_but'
        uart_puts(",'joy_but':");
        itoc((button < 512) ? 0 : 1, printBuffer, 4);
        uart_puts(printBuffer);

        // initialize 'A' button
        uart_puts(",'A':");

        itoc(a, printBuffer, 256);
        uart_puts(printBuffer);

        // initialize 'B' button
        uart_puts(",'B':");
        itoc(b, printBuffer, 256);
        uart_puts(printBuffer);

        // initialize 'X' button
        uart_puts(",'X':");
        itoc(x, printBuffer, 256);
        uart_puts(printBuffer);

        // initialize 'Y' button
        uart_puts(",'Y':");
        itoc(y, printBuffer, 256);
        uart_puts(printBuffer);

        // initialize 'Select' button
        uart_puts(",'Select':");
        itoc(select, printBuffer, 256);
        uart_puts(printBuffer);

        // initialize 'Start' button
        uart_puts(",'Start':");
        itoc(start, printBuffer, 256);
        uart_puts(printBuffer);

        // close dictionary and send newline
        uart_puts("}\n");

        delay( 10 );

    }

    while(1) asm volatile("nop");
}





