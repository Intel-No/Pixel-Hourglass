/* Symbolic flags only. Always ready unless set by the test. */
static struct { uint32_t CR2, IER, CR1, SSI, ISR, DR; } spi_regs;
#define CW_SPI (&spi_regs)
enum {
    SPI_ISR_TXE_Msk=1, SPI_ISR_BUSY_Msk=2, SPI_ISR_MODF_Msk=4,
    SPI_ISR_SSERR_Msk=8, SPI_ISR_OV_Msk=16, SPI_ISR_UD_Msk=32,
    SPI_CR2_EN_Msk=1, SPI_SSI_SSI_Msk=1,
    SPI_Direction_1Line_TxOnly=0, SPI_Mode_Master=0, SPI_DataSize_8b=0,
    SPI_CPOL_Low=0, SPI_CPHA_1Edge=0, SPI_NSS_Soft=0,
    SPI_BaudRatePrescaler_2=0, SPI_FirstBit_MSB=0, SPI_Speed_High=0
};
