/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.c
  * @brief          : Main program body
  ******************************************************************************
  * @attention
  *
  * Copyright (c) 2026 STMicroelectronics.
  * All rights reserved.
  *
  * This software is licensed under terms that can be found in the LICENSE file
  * in the root directory of this software component.
  * If no LICENSE file comes with this software, it is provided AS-IS.
  *
  ******************************************************************************
  */
/* USER CODE END Header */
/* Includes ------------------------------------------------------------------*/
#include "main.h"
#include "cmsis_os.h"

/* Private includes ----------------------------------------------------------*/
/* USER CODE BEGIN Includes */
#include <stdio.h>
#include <stdint.h>
#include "mac_key.h"

extern void mac_bridgeinit(void);

extern int verify_mac(
    const uint8_t *message,
    const uint8_t *key,
    const uint8_t *tag
);
/* USER CODE END Includes */

/* Private typedef -----------------------------------------------------------*/
/* USER CODE BEGIN PTD */

/* USER CODE END PTD */

/* Private define ------------------------------------------------------------*/
/* USER CODE BEGIN PD */

/* USER CODE END PD */

/* Private macro -------------------------------------------------------------*/
/* USER CODE BEGIN PM */

/* USER CODE END PM */

/* Private variables ---------------------------------------------------------*/

COM_InitTypeDef BspCOMInit;
I2C_HandleTypeDef hi2c1;

UART_HandleTypeDef huart2;

/* Definitions for defaultTask */
osThreadId_t defaultTaskHandle;
const osThreadAttr_t defaultTask_attributes = {
  .name = "defaultTask",
  .priority = (osPriority_t) osPriorityNormal,
  .stack_size = 2048 * 4
};
/* USER CODE BEGIN PV */
#define TL_FRAME_SIZE 57

uint8_t rx_byte;

volatile uint8_t tl_frame_ready = 0;
volatile uint8_t tl_index = 0;

uint8_t tl_frame[TL_FRAME_SIZE];
volatile uint16_t debug_crc_result = 0;
volatile uint8_t debug_crc_passed = 0;
volatile uint32_t debug_received_count = 0;
static uint16_t last_sequence = 0;
static uint8_t sequence_initialized = 0;
static uint8_t requested_phase = 0;
#define DEMO_YELLOW_MS  2000U
#define DEMO_ALL_RED_MS 1000U

static uint32_t phase_start_ms = 0;
static volatile uint8_t simulated_phase = 0;
#define LINK_TIMEOUT_MS 300U
#define RECOVERY_FRAMES 10U

static uint32_t last_valid_frame_ms = 0;
static volatile uint8_t safe_mode = 1;
static volatile uint8_t recovery_count = 0;
#define FLASH_INTERVAL_MS 500U
#define AUDIT_CAPACITY 32U

static volatile uint8_t simulated_red_on = 1;
static volatile uint8_t rx_invalid = 0;
static uint32_t last_flash_ms = 0;

static char audit_log[AUDIT_CAPACITY][100];
static volatile uint32_t audit_count = 0;
volatile int debug_mac_valid = -1;
volatile int debug_mac_invalid = -1;
volatile int debug_project_mac[3] = {-1, -1, -1};
volatile uint32_t debug_mac_cycles = 0;
volatile uint32_t debug_mac_us = 0;
volatile uint32_t debug_stack_free = 0;
volatile uint32_t debug_mac_rejected = 0;
volatile uint32_t debug_replay_rejected = 0;
static uint16_t last_emergency_sequence = 0;
static uint8_t emergency_sequence_initialized = 0;
static uint8_t mac_ready = 0;
#define PED_CROSS_MS 5000U
#define MIN_GREEN_MS 10000U

#define PED_DEBOUNCE_MS 30U

volatile uint8_t ped_pending = 0, ped_active = 0;
volatile uint32_t ped_ns_count = 0, ped_ew_count = 0;
static uint32_t ped_start = 0;
static uint8_t emergency_active = 0;

/* USER CODE END PV */

/* Private function prototypes -----------------------------------------------*/
void SystemClock_Config(void);
static void MX_GPIO_Init(void);
static void MX_ICACHE_Init(void);
static void MX_USART2_UART_Init(void);
static void MX_I2C1_Init(void);
void StartDefaultTask(void *argument);

/* USER CODE BEGIN PFP */

/* USER CODE END PFP */

/* Private user code ---------------------------------------------------------*/
/* USER CODE BEGIN 0 */
typedef enum
{
    TRAFFIC_RED,
    TRAFFIC_GREEN,
    TRAFFIC_YELLOW
} TrafficState;

typedef enum
{
    ALL_RED,
    NS_GREEN,
    NS_YELLOW,
    EW_GREEN,
    EW_YELLOW
} IntersectionState;

IntersectionState intersectionState = ALL_RED;
uint32_t intersectionStartTime = 0;
uint32_t intersectionDuration = 2000;
uint8_t nextDirectionNS = 1;
TrafficState currentState = TRAFFIC_RED;
uint32_t stateStartTime = 0;
uint32_t stateDuration = 5000;
void UpdateIntersectionLEDs(void)
{
    // Turn off all 12 external LEDs
    HAL_GPIO_WritePin(GPIOE,
        NORTH_RED_Pin | NORTH_YELLOW_Pin | NORTH_GREEN_Pin |
        SOUTH_RED_Pin | SOUTH_YELLOW_Pin | SOUTH_GREEN_Pin |
        EAST_RED_Pin | EAST_YELLOW_Pin | EAST_GREEN_Pin |
        WEST_RED_Pin | WEST_YELLOW_Pin | WEST_GREEN_Pin,
        GPIO_PIN_RESET);

    switch (intersectionState)
    {
        case ALL_RED:
            HAL_GPIO_WritePin(GPIOE,
                NORTH_RED_Pin | SOUTH_RED_Pin |
                EAST_RED_Pin | WEST_RED_Pin,
                GPIO_PIN_SET);
            break;

        case NS_GREEN:
            HAL_GPIO_WritePin(GPIOE,
                NORTH_GREEN_Pin | SOUTH_GREEN_Pin |
                EAST_RED_Pin | WEST_RED_Pin,
                GPIO_PIN_SET);
            break;

        case NS_YELLOW:
            HAL_GPIO_WritePin(GPIOE,
                NORTH_YELLOW_Pin | SOUTH_YELLOW_Pin |
                EAST_RED_Pin | WEST_RED_Pin,
                GPIO_PIN_SET);
            break;

        case EW_GREEN:
            HAL_GPIO_WritePin(GPIOE,
                NORTH_RED_Pin | SOUTH_RED_Pin |
                EAST_GREEN_Pin | WEST_GREEN_Pin,
                GPIO_PIN_SET);
            break;

        case EW_YELLOW:
            HAL_GPIO_WritePin(GPIOE,
                NORTH_RED_Pin | SOUTH_RED_Pin |
                EAST_YELLOW_Pin | WEST_YELLOW_Pin,
                GPIO_PIN_SET);
            break;

        default:
            HAL_GPIO_WritePin(GPIOE,
                NORTH_RED_Pin | SOUTH_RED_Pin |
                EAST_RED_Pin | WEST_RED_Pin,
                GPIO_PIN_SET);
            break;
    }
}
uint16_t CalculateCRC16(const uint8_t *data, uint16_t length)
{
    uint16_t crc = 0xFFFF;

    for (uint16_t i = 0; i < length; i++)
    {
        crc ^= ((uint16_t)data[i] << 8);

        for (uint8_t bit = 0; bit < 8; bit++)
        {
            if (crc & 0x8000)
            {
                crc = (crc << 1) ^ 0x1021;
            }
            else
            {
                crc = crc << 1;
            }
        }
    }

    return crc;
}
int HexValue(uint8_t c)
{
    if (c >= '0' && c <= '9')
        return c - '0';

    if (c >= 'A' && c <= 'F')
        return c - 'A' + 10;

    return -1;
}
static int ReadNumber(const uint8_t *data, uint8_t length)
{
    int value = 0;

    for (uint8_t i = 0; i < length; i++)
    {
        if (data[i] < '0' || data[i] > '9')
            return -1;

        value = value * 10 + (data[i] - '0');
    }

    return value;
}

int ValidateTLFrame(const uint8_t *frame)
{
    // Check message start, version and end
    if (frame[0] != '$' ||
        frame[1] != 'T' ||
        frame[2] != 'L' ||
        frame[4] != '1' ||
        frame[51] != '*' ||
        frame[56] != '\n')
    {
        return 0;
    }

    // Check comma positions
    const uint8_t commas[] = {
        3, 5, 11, 14, 17, 20, 23, 25, 27, 31, 34
    };

    for (uint8_t i = 0; i < sizeof(commas); i++)
    {
        if (frame[commas[i]] != ',')
            return 0;
    }

    // Read the received 4-digit hexadecimal CRC
    uint16_t received_crc = 0;

    for (uint8_t i = 52; i <= 55; i++)
    {
        int value = HexValue(frame[i]);

        if (value < 0)
            return 0;

        received_crc = (received_crc << 4) | value;
    }

    // Calculate CRC over bytes 1 through 50
    uint16_t calculated_crc = CalculateCRC16(frame + 1, 50);

    if (received_crc != calculated_crc)
        return 0;

    // Sequence number
    int seq = ReadNumber(frame + 6, 5);

    if (seq < 0 || seq > 65535)
        return 0;

    // Vehicle counts
    if (ReadNumber(frame + 12, 2) < 0 ||
        ReadNumber(frame + 15, 2) < 0 ||
        ReadNumber(frame + 18, 2) < 0 ||
        ReadNumber(frame + 21, 2) < 0)
        return 0;

    // Emergency flag
    if (frame[24] != '0' && frame[24] != '1')
        return 0;

    // Confidence
    int confidence = ReadNumber(frame + 28, 3);

    if (confidence < 0 || confidence > 100)
        return 0;

    // Emergency direction
    if (frame[24] == '1')
    {
        if (frame[26] != 'N' &&
            frame[26] != 'S' &&
            frame[26] != 'E' &&
            frame[26] != 'W')
            return 0;
    }
    else
    {
        if (frame[26] != '-' || confidence != 0)
            return 0;
    }

    // Proposed phase
    int phase = ReadNumber(frame + 32, 2);

    if (phase != 0 && phase != 1 && phase != 3)
        return 0;

    // Authentication tag format
    for (uint8_t i = 35; i <= 50; i++)
    {
        if (HexValue(frame[i]) < 0)
            return 0;

        if (frame[24] == '0' && frame[i] != '0')
            return 0;
    }

    return 1;
}
static uint8_t IsFreshSequence(uint16_t seq)
{
    if (!sequence_initialized)
    {
        last_sequence = seq;
        sequence_initialized = 1;
        return 1;
    }

    uint16_t delta = (uint16_t)(seq - last_sequence);

    if (delta == 0 || delta >= 32768)
        return 0;

    last_sequence = seq;
    return 1;
}
static int VerifyEmergency(const uint8_t *frame)
{
    uint8_t tag[8];
    for (unsigned i = 0; i < 8; ++i) {
        int hi = HexValue(frame[35 + 2*i]);
        int lo = HexValue(frame[36 + 2*i]);
        if (hi < 0 || lo < 0) return 0;
        tag[i] = (uint8_t)((hi << 4) | lo);
    }
    uint32_t start = DWT->CYCCNT;
    int valid = verify_mac(frame + 1, emergency_key, tag);
    debug_mac_cycles = DWT->CYCCNT - start;
    debug_mac_us = SystemCoreClock ? (uint32_t)((uint64_t)debug_mac_cycles * 1000000U / SystemCoreClock) : 0;
    return valid == 1;
}

static void ProcessPhaseRequest(const uint8_t *frame)
{
    if (frame[24] == '1')
        requested_phase = (frame[26] == 'N' || frame[26] == 'S') ? 1 : 3;
    else
        requested_phase = (uint8_t)ReadNumber(frame + 32, 2);
}

static void PollPedButtons(uint32_t now)
{
    static uint8_t raw[2] = {1,1}, stable[2] = {1,1};
    static uint32_t changed[2] = {0,0};
    uint8_t sample[2] = {HAL_GPIO_ReadPin(GPIOC, GPIO_PIN_6),
                         HAL_GPIO_ReadPin(GPIOD, GPIO_PIN_11)};
    for (unsigned i = 0; i < 2; ++i) {
        if (sample[i] != raw[i]) { raw[i] = sample[i]; changed[i] = now; }
        if (raw[i] != stable[i] && now - changed[i] >= PED_DEBOUNCE_MS) {
            stable[i] = raw[i];
            if (!stable[i]) {
                if (i == 0) ped_ns_count++; else ped_ew_count++;
                if (!safe_mode) ped_pending |= (uint8_t)(1U << i);
            }
        }
    }
}

static void UpdateSimulatedPhase(uint32_t now)
{
    uint32_t elapsed = now - phase_start_ms;
    uint8_t next = simulated_phase;
    if (ped_active) {
        if (now - ped_start < PED_CROSS_MS) return;
        ped_active = 0;
        phase_start_ms = now;
        return;
    }
    uint8_t target = requested_phase;
    if (ped_pending && !emergency_active) {
        target = 0;
        if (simulated_phase == 0 && elapsed >= DEMO_ALL_RED_MS) {
            ped_active = ped_pending;
            ped_pending = 0;
            ped_start = now;
            return;
        }
    }

    switch (simulated_phase)
    {
        case 0:
            if (elapsed >= DEMO_ALL_RED_MS)
                next = target;
            break;

        case 1:
            if (target != 1 &&
                (emergency_active || elapsed >= MIN_GREEN_MS))
                next = 2;
            break;

        case 2:
            if (elapsed >= DEMO_YELLOW_MS)
                next = 0;
            break;

        case 3:
            if (target != 3 &&
                (emergency_active || elapsed >= MIN_GREEN_MS))
                next = 4;
            break;

        case 4:
            if (elapsed >= DEMO_YELLOW_MS)
                next = 0;
            break;

        default:
            next = 0;
            break;
    }

    if (next != simulated_phase)
    {
        simulated_phase = next;
        phase_start_ms = now;
    }
}
static void CheckLinkTimeout(uint32_t now)
{
    if (now - last_valid_frame_ms >= LINK_TIMEOUT_MS)
    {
        safe_mode = 1;
        recovery_count = 0;
        requested_phase = 0;
        simulated_phase = 0;
        phase_start_ms = now;
        ped_pending = 0;
        ped_active = 0;
        emergency_active = 0;
        sequence_initialized = 0;   /* FIX 1: the Pi restarted (seq back to 0) -> resync on its next frame */
    }
}

static void RegisterValidFrame(uint32_t now)
{
    last_valid_frame_ms = now;

    if (safe_mode)
    {
        recovery_count++;

        if (recovery_count >= RECOVERY_FRAMES)
        {
            safe_mode = 0;
            recovery_count = 0;
            requested_phase = 0;
            simulated_phase = 0;
            phase_start_ms = now;
        }
    }
}

static void RegisterInvalidFrame(void)
{
    if (safe_mode)
    {
        recovery_count = 0;
    }
}

static void UpdateSafeSimulation(uint32_t now)
{
    if (safe_mode)
    {
        simulated_phase = 0;

        if (now - last_flash_ms >= FLASH_INTERVAL_MS)
        {
            simulated_red_on = !simulated_red_on;
            last_flash_ms = now;
        }
    }
    else
    {
        simulated_red_on = 1;
    }
}
static void LogAudit(const uint8_t *frame,
                     const char *event,
                     const char *decision,
                     uint8_t reason)
{
    uint32_t index = audit_count % AUDIT_CAPACITY;

    snprintf(
        audit_log[index],
        sizeof(audit_log[index]),
        "STM,%08lu,RX,%.5s,%s,%.2s,%02u,%s,%02u,",
        (unsigned long)(osKernelGetTickCount() % 100000000UL),
        (const char *)(frame + 6),
        event,
        (const char *)(frame + 32),
        (unsigned int)simulated_phase,
        decision,
        (unsigned int)reason
    );

    audit_count++;
}
static void SendACK(const uint8_t *frame,
                    uint8_t phase,
                    const char *decision,
                    uint8_t reason)
{
    char ack[38];

    uint32_t tick = osKernelGetTickCount() % 100000000UL;

    int length = snprintf(
        ack, sizeof(ack),
        "$ACK,1,%.5s,%02u,%s,%02u,%08lu",
        (const char *)(frame + 6),
        (unsigned int)phase,
        decision,
        (unsigned int)reason,
        (unsigned long)tick
    );

    if (length != 31)
        return;

    uint16_t crc = CalculateCRC16(
        (const uint8_t *)(ack + 1), 30
    );

    int suffix = snprintf(
        ack + 31, sizeof(ack) - 31,
        "*%04X\n",
        (unsigned int)crc
    );

    if (suffix != 6)
        return;

    HAL_UART_Transmit(
        &huart2,
        (uint8_t *)ack,
        37,
        20
    );
}
static void TestAdaMAC(void)
{
    static const uint8_t message[] =
        "TL,1,00042,03,02,00,01,1,W,085,03,";

    static const uint8_t key[32] = {
        0x00, 0x01, 0x02, 0x03,
        0x04, 0x05, 0x06, 0x07,
        0x08, 0x09, 0x0A, 0x0B,
        0x0C, 0x0D, 0x0E, 0x0F,
        0x10, 0x11, 0x12, 0x13,
        0x14, 0x15, 0x16, 0x17,
        0x18, 0x19, 0x1A, 0x1B,
        0x1C, 0x1D, 0x1E, 0x1F
    };

    static const uint8_t valid_tag[8] = {
        0x2A, 0x3B, 0x60, 0xDC,
        0x6B, 0x1C, 0x15, 0xA3
    };

    static const uint8_t invalid_tag[8] = {
        0x2B, 0x3B, 0x60, 0xDC,
        0x6B, 0x1C, 0x15, 0xA3
    };

    debug_mac_valid =
        verify_mac(message, key, valid_tag);

    debug_mac_invalid =
        verify_mac(message, key, invalid_tag);
}
static void TestProjectMAC(void)
{
    static const uint8_t frames[3][58] = {
        "$TL,1,00042,03,02,00,01,1,W,085,03,4E9FA6E3150D427F*B828\n",
        "$TL,1,00043,03,02,00,01,1,W,085,03,A79A4F6AEB5654E0*0101\n",
        "$TL,1,00042,03,02,00,01,1,W,085,03,0123456789ABCDEF*CC8F\n"
    };
    CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
    DWT->CYCCNT = 0;
    DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;
    for (unsigned i = 0; i < 3; ++i)
        debug_project_mac[i] = ValidateTLFrame(frames[i]) ? VerifyEmergency(frames[i]) : -2;
    mac_ready = debug_project_mac[0] == 1 && debug_project_mac[1] == 1 && debug_project_mac[2] == 0;
}
#define LED_TEST_MODE 0

static void TestAllLEDs(void)
{
    const uint16_t pins[] = {
        NORTH_RED_Pin,
        NORTH_YELLOW_Pin,
        NORTH_GREEN_Pin,

        SOUTH_RED_Pin,
        SOUTH_YELLOW_Pin,
        SOUTH_GREEN_Pin,

        EAST_RED_Pin,
        EAST_YELLOW_Pin,
        EAST_GREEN_Pin,

        WEST_RED_Pin,
        WEST_YELLOW_Pin,
        WEST_GREEN_Pin
    };

    while (1)
    {
        for (int i = 0; i < 12; i++)
        {
            HAL_GPIO_WritePin(GPIOE, pins[i], GPIO_PIN_SET);

            osDelay(1000);

            HAL_GPIO_WritePin(GPIOE, pins[i], GPIO_PIN_RESET);

            osDelay(200);
        }
    }
}
/* USER CODE END 0 */

/**
  * @brief  The application entry point.
  * @retval int
  */
int main(void)
{

  /* USER CODE BEGIN 1 */

  /* USER CODE END 1 */

  /* MCU Configuration--------------------------------------------------------*/

  /* Reset of all peripherals, Initializes the Flash interface and the Systick. */
  HAL_Init();

  /* USER CODE BEGIN Init */

  /* USER CODE END Init */

  /* Configure the system clock */
  SystemClock_Config();

  /* USER CODE BEGIN SysInit */

  /* USER CODE END SysInit */

  /* Initialize all configured peripherals */
  MX_GPIO_Init();
  MX_ICACHE_Init();
  MX_USART2_UART_Init();
  // MX_I2C1_Init();  /* LCD omitted */
  /* USER CODE BEGIN 2 */
  HAL_UART_Receive_IT(&huart2, &rx_byte, 1);
  //uint8_t startup_msg[] = "STM32_UART_READY";

 /* HAL_UART_Transmit(&huart2, startup_msg,
                    sizeof(startup_msg) - 1, 100); */
  const uint8_t test_frame[] =
      "$TL,1,00042,03,01,00,02,0,-,000,03,0000000000000000";

  debug_crc_result = CalculateCRC16(test_frame + 1, 50);

  debug_crc_passed = (debug_crc_result == 0xD163);
 // __NOP();  // Breakpoint here
  mac_bridgeinit();
  TestAdaMAC();
  /* USER CODE END 2 */

  /* Init scheduler */
  osKernelInitialize();

  /* USER CODE BEGIN RTOS_MUTEX */
  /* add mutexes, ... */
  /* USER CODE END RTOS_MUTEX */

  /* USER CODE BEGIN RTOS_SEMAPHORES */
  /* add semaphores, ... */
  /* USER CODE END RTOS_SEMAPHORES */

  /* USER CODE BEGIN RTOS_TIMERS */
  /* start timers, add new ones, ... */
  /* USER CODE END RTOS_TIMERS */

  /* USER CODE BEGIN RTOS_QUEUES */
  /* add queues, ... */
  /* USER CODE END RTOS_QUEUES */

  /* Create the thread(s) */
  /* creation of defaultTask */
  defaultTaskHandle = osThreadNew(StartDefaultTask, NULL, &defaultTask_attributes);

  /* USER CODE BEGIN RTOS_THREADS */
  /* add threads, ... */
  /* USER CODE END RTOS_THREADS */

  /* USER CODE BEGIN RTOS_EVENTS */
  /* add events, ... */
  /* USER CODE END RTOS_EVENTS */

  /* Initialize leds */
  BSP_LED_Init(LED_GREEN);
  BSP_LED_Init(LED_BLUE);
  BSP_LED_Init(LED_RED);

  /* Initialize USER push-button, will be used to trigger an interrupt each time it's pressed.*/
  BSP_PB_Init(BUTTON_USER, BUTTON_MODE_EXTI);

  /* Initialize COM1 port (115200, 8 bits (7-bit data + 1 stop bit), no parity */
  BspCOMInit.BaudRate   = 115200;
  BspCOMInit.WordLength = COM_WORDLENGTH_8B;
  BspCOMInit.StopBits   = COM_STOPBITS_1;
  BspCOMInit.Parity     = COM_PARITY_NONE;
  BspCOMInit.HwFlowCtl  = COM_HWCONTROL_NONE;
  if (BSP_COM_Init(COM1, &BspCOMInit) != BSP_ERROR_NONE)
  {
    Error_Handler();
  }

  /* Start scheduler */
  osKernelStart();

  /* We should never get here as control is now taken by the scheduler */

  /* Infinite loop */
  /* USER CODE BEGIN WHILE */
  while (1)
  {

    /* USER CODE END WHILE */

    /* USER CODE BEGIN 3 */
  }
  /* USER CODE END 3 */
}

/**
  * @brief System Clock Configuration
  * @retval None
  */
void SystemClock_Config(void)
{
  RCC_OscInitTypeDef RCC_OscInitStruct = {0};
  RCC_ClkInitTypeDef RCC_ClkInitStruct = {0};

  /** Configure the main internal regulator output voltage
  */
  if (HAL_PWREx_ControlVoltageScaling(PWR_REGULATOR_VOLTAGE_SCALE0) != HAL_OK)
  {
    Error_Handler();
  }

  /** Initializes the RCC Oscillators according to the specified parameters
  * in the RCC_OscInitTypeDef structure.
  */
  RCC_OscInitStruct.OscillatorType = RCC_OSCILLATORTYPE_MSI;
  RCC_OscInitStruct.MSIState = RCC_MSI_ON;
  RCC_OscInitStruct.MSICalibrationValue = RCC_MSICALIBRATION_DEFAULT;
  RCC_OscInitStruct.MSIClockRange = RCC_MSIRANGE_6;
  RCC_OscInitStruct.PLL.PLLState = RCC_PLL_ON;
  RCC_OscInitStruct.PLL.PLLSource = RCC_PLLSOURCE_MSI;
  RCC_OscInitStruct.PLL.PLLM = 1;
  RCC_OscInitStruct.PLL.PLLN = 55;
  RCC_OscInitStruct.PLL.PLLP = RCC_PLLP_DIV7;
  RCC_OscInitStruct.PLL.PLLQ = RCC_PLLQ_DIV2;
  RCC_OscInitStruct.PLL.PLLR = RCC_PLLR_DIV2;
  if (HAL_RCC_OscConfig(&RCC_OscInitStruct) != HAL_OK)
  {
    Error_Handler();
  }

  /** Initializes the CPU, AHB and APB buses clocks
  */
  RCC_ClkInitStruct.ClockType = RCC_CLOCKTYPE_HCLK|RCC_CLOCKTYPE_SYSCLK
                              |RCC_CLOCKTYPE_PCLK1|RCC_CLOCKTYPE_PCLK2;
  RCC_ClkInitStruct.SYSCLKSource = RCC_SYSCLKSOURCE_PLLCLK;
  RCC_ClkInitStruct.AHBCLKDivider = RCC_SYSCLK_DIV1;
  RCC_ClkInitStruct.APB1CLKDivider = RCC_HCLK_DIV1;
  RCC_ClkInitStruct.APB2CLKDivider = RCC_HCLK_DIV1;

  if (HAL_RCC_ClockConfig(&RCC_ClkInitStruct, FLASH_LATENCY_5) != HAL_OK)
  {
    Error_Handler();
  }
}

/**
  * @brief I2C1 Initialization Function
  * @param None
  * @retval None
  */
static void MX_I2C1_Init(void)
{

  /* USER CODE BEGIN I2C1_Init 0 */

  /* USER CODE END I2C1_Init 0 */

  /* USER CODE BEGIN I2C1_Init 1 */

  /* USER CODE END I2C1_Init 1 */
  hi2c1.Instance = I2C1;
  hi2c1.Init.Timing = 0x60514452;
  hi2c1.Init.OwnAddress1 = 0;
  hi2c1.Init.AddressingMode = I2C_ADDRESSINGMODE_7BIT;
  hi2c1.Init.DualAddressMode = I2C_DUALADDRESS_DISABLE;
  hi2c1.Init.OwnAddress2 = 0;
  hi2c1.Init.OwnAddress2Masks = I2C_OA2_NOMASK;
  hi2c1.Init.GeneralCallMode = I2C_GENERALCALL_DISABLE;
  hi2c1.Init.NoStretchMode = I2C_NOSTRETCH_DISABLE;
  if (HAL_I2C_Init(&hi2c1) != HAL_OK)
  {
    Error_Handler();
  }

  /** Configure Analogue filter
  */
  if (HAL_I2CEx_ConfigAnalogFilter(&hi2c1, I2C_ANALOGFILTER_ENABLE) != HAL_OK)
  {
    Error_Handler();
  }

  /** Configure Digital filter
  */
  if (HAL_I2CEx_ConfigDigitalFilter(&hi2c1, 0) != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE BEGIN I2C1_Init 2 */

  /* USER CODE END I2C1_Init 2 */

}

/**
  * @brief ICACHE Initialization Function
  * @param None
  * @retval None
  */
static void MX_ICACHE_Init(void)
{

  /* USER CODE BEGIN ICACHE_Init 0 */

  /* USER CODE END ICACHE_Init 0 */

  /* USER CODE BEGIN ICACHE_Init 1 */

  /* USER CODE END ICACHE_Init 1 */

  /** Enable instruction cache in 1-way (direct mapped cache)
  */
  if (HAL_ICACHE_ConfigAssociativityMode(ICACHE_1WAY) != HAL_OK)
  {
    Error_Handler();
  }
  if (HAL_ICACHE_Enable() != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE BEGIN ICACHE_Init 2 */

  /* USER CODE END ICACHE_Init 2 */

}

/**
  * @brief USART2 Initialization Function
  * @param None
  * @retval None
  */
static void MX_USART2_UART_Init(void)
{

  /* USER CODE BEGIN USART2_Init 0 */

  /* USER CODE END USART2_Init 0 */

  /* USER CODE BEGIN USART2_Init 1 */

  /* USER CODE END USART2_Init 1 */
  huart2.Instance = USART2;
  huart2.Init.BaudRate = 115200;
  huart2.Init.WordLength = UART_WORDLENGTH_8B;
  huart2.Init.StopBits = UART_STOPBITS_1;
  huart2.Init.Parity = UART_PARITY_NONE;
  huart2.Init.Mode = UART_MODE_TX_RX;
  huart2.Init.HwFlowCtl = UART_HWCONTROL_NONE;
  huart2.Init.OverSampling = UART_OVERSAMPLING_16;
  huart2.Init.OneBitSampling = UART_ONE_BIT_SAMPLE_DISABLE;
  huart2.Init.ClockPrescaler = UART_PRESCALER_DIV1;
  huart2.AdvancedInit.AdvFeatureInit = UART_ADVFEATURE_NO_INIT;
  if (HAL_UART_Init(&huart2) != HAL_OK)
  {
    Error_Handler();
  }
  if (HAL_UARTEx_SetTxFifoThreshold(&huart2, UART_TXFIFO_THRESHOLD_1_8) != HAL_OK)
  {
    Error_Handler();
  }
  if (HAL_UARTEx_SetRxFifoThreshold(&huart2, UART_RXFIFO_THRESHOLD_1_8) != HAL_OK)
  {
    Error_Handler();
  }
  if (HAL_UARTEx_DisableFifoMode(&huart2) != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE BEGIN USART2_Init 2 */

  /* USER CODE END USART2_Init 2 */

}

/**
  * @brief GPIO Initialization Function
  * @param None
  * @retval None
  */
static void MX_GPIO_Init(void)
{
  GPIO_InitTypeDef GPIO_InitStruct = {0};
  /* USER CODE BEGIN MX_GPIO_Init_1 */

  /* USER CODE END MX_GPIO_Init_1 */

  /* GPIO Ports Clock Enable */
  __HAL_RCC_GPIOE_CLK_ENABLE();
  __HAL_RCC_GPIOC_CLK_ENABLE();
  __HAL_RCC_GPIOA_CLK_ENABLE();
  __HAL_RCC_GPIOD_CLK_ENABLE();
  __HAL_RCC_GPIOB_CLK_ENABLE();

  /*Configure GPIO pin Output Level */
  HAL_GPIO_WritePin(GPIOE, NORTH_RED_Pin|NORTH_YELLOW_Pin|NORTH_GREEN_Pin|SOUTH_RED_Pin
                          |SOUTH_YELLOW_Pin|SOUTH_GREEN_Pin|EAST_RED_Pin|EAST_YELLOW_Pin
                          |EAST_GREEN_Pin|WEST_RED_Pin|WEST_YELLOW_Pin|WEST_GREEN_Pin, GPIO_PIN_RESET);

  /*Configure GPIO pins : NORTH_RED_Pin NORTH_YELLOW_Pin NORTH_GREEN_Pin SOUTH_RED_Pin
                           SOUTH_YELLOW_Pin SOUTH_GREEN_Pin EAST_RED_Pin EAST_YELLOW_Pin
                           EAST_GREEN_Pin WEST_RED_Pin WEST_YELLOW_Pin WEST_GREEN_Pin */
  GPIO_InitStruct.Pin = NORTH_RED_Pin|NORTH_YELLOW_Pin|NORTH_GREEN_Pin|SOUTH_RED_Pin
                          |SOUTH_YELLOW_Pin|SOUTH_GREEN_Pin|EAST_RED_Pin|EAST_YELLOW_Pin
                          |EAST_GREEN_Pin|WEST_RED_Pin|WEST_YELLOW_Pin|WEST_GREEN_Pin;
  GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_LOW;
  HAL_GPIO_Init(GPIOE, &GPIO_InitStruct);

  /*Configure GPIO pins : PED_NS_Pin PED_EW_Pin */
  GPIO_InitStruct.Pin = GPIO_PIN_6;
  GPIO_InitStruct.Mode = GPIO_MODE_INPUT;
  GPIO_InitStruct.Pull = GPIO_PULLUP;
  HAL_GPIO_Init(GPIOC, &GPIO_InitStruct);
  GPIO_InitStruct.Pin = GPIO_PIN_11;
  HAL_GPIO_Init(GPIOD, &GPIO_InitStruct);

  /* USER CODE BEGIN MX_GPIO_Init_2 */

  /* USER CODE END MX_GPIO_Init_2 */
}

/* USER CODE BEGIN 4 */
void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
    if (huart->Instance == USART2)
    {
        if (tl_frame_ready == 0)
        {
            if (rx_byte == '$')
            {
                if (tl_index != 0)
                    rx_invalid = 1;

                tl_index = 0;
                tl_frame[tl_index++] = rx_byte;
            }
            else if (tl_index != 0)
            {
                tl_frame[tl_index++] = rx_byte;

                if (tl_index == TL_FRAME_SIZE)
                {
                    if (rx_byte == '\n')
                        tl_frame_ready = 1;
                    else
                        rx_invalid = 1;

                    tl_index = 0;
                }
                else if (rx_byte == '\n')
                {
                    rx_invalid = 1;
                    tl_index = 0;
                }
            }
        }
        else
        {
            rx_invalid = 1;
        }

        HAL_UART_Receive_IT(&huart2, &rx_byte, 1);
    }
}
/* FIX 4: after a UART error (e.g. overrun while paused in the debugger) HAL stops receiving.
   Restart reception so the link can never go silent forever. */
void HAL_UART_ErrorCallback(UART_HandleTypeDef *huart)
{
    if (huart->Instance == USART2)
    {
        tl_index = 0;
        rx_invalid = 1;
        HAL_UART_Receive_IT(&huart2, &rx_byte, 1);
    }
}

#define NORTH_ALL  (NORTH_RED_Pin | NORTH_YELLOW_Pin | NORTH_GREEN_Pin)
#define EAST_ALL   (EAST_RED_Pin  | EAST_YELLOW_Pin  | EAST_GREEN_Pin)

#define GREEN_MS     8000
#define YELLOW_MS    2000
#define ALL_RED_MS   1000


/* USER CODE END 4 */

/* USER CODE BEGIN Header_StartDefaultTask */
/**
  * @brief  Function implementing the defaultTask thread.
  * @param  argument: Not used
  * @retval None
  */
/* USER CODE END Header_StartDefaultTask */
void StartDefaultTask(void *argument)
{
  /* USER CODE BEGIN 5 */
#if LED_TEST_MODE
    TestAllLEDs();
#endif
    intersectionState = ALL_RED;
    UpdateIntersectionLEDs();

    TestProjectMAC();
    debug_stack_free = osThreadGetStackSpace(osThreadGetId());
    last_valid_frame_ms = osKernelGetTickCount();
    phase_start_ms = osKernelGetTickCount();

    for (;;)
    {
        uint32_t now = osKernelGetTickCount();

        CheckLinkTimeout(now);
        PollPedButtons(now);

        if (rx_invalid)
        {
            rx_invalid = 0;
            RegisterInvalidFrame();
        }

        if (tl_frame_ready == 1)
        {
            if (ValidateTLFrame(tl_frame))
            {
                uint16_t seq =
                    (uint16_t)ReadNumber(tl_frame + 6, 5);

                uint8_t emergency = tl_frame[24] == '1';
                if (emergency && (!mac_ready || !VerifyEmergency(tl_frame)))
                {
                    debug_mac_rejected++;
                    RegisterInvalidFrame();
                    SendACK(tl_frame, simulated_phase, "REJ", 3);
                    LogAudit(tl_frame, "BAD_MAC", "REJ", 3);
                }
                else if (emergency && emergency_sequence_initialized && seq <= last_emergency_sequence)
                {
                    debug_replay_rejected++;
                    RegisterInvalidFrame();
                    SendACK(tl_frame, simulated_phase, "REJ", 3);
                    LogAudit(tl_frame, "REPLAY", "REJ", 3);
                }
                else if (!IsFreshSequence(seq))
                {
                    RegisterInvalidFrame();
                    if (emergency) {
                        debug_replay_rejected++;
                        SendACK(tl_frame, simulated_phase, "REJ", 3);
                        LogAudit(tl_frame, "REPLAY", "REJ", 3);
                    } else LogAudit(tl_frame, "DROP_STALE", "---", 99);
                }
                else
                {
                    debug_received_count++;
                    BSP_LED_Toggle(LED_GREEN);
                    RegisterValidFrame(now);
                    if (safe_mode) {
                        SendACK(tl_frame, 0, "REJ", 6);
                        LogAudit(tl_frame, "REJECT", "REJ", 6);
                    } else {
                        if (emergency) {
                            last_emergency_sequence = seq;
                            emergency_sequence_initialized = 1;
                        }
                        emergency_active = emergency;
                        ProcessPhaseRequest(tl_frame);
                        UpdateSimulatedPhase(now);
                        SendACK(tl_frame, simulated_phase, "ACC", 0);
                        LogAudit(tl_frame, "ACCEPT", "ACC", 0);
                    }
                }
                debug_stack_free = osThreadGetStackSpace(osThreadGetId());
            }
            else
            {
                RegisterInvalidFrame();
                LogAudit(tl_frame, "DROP_INVALID", "---", 99);
            }

            tl_frame_ready = 0;
        }

        if (!safe_mode)
        {
            UpdateSimulatedPhase(osKernelGetTickCount());
        }

        UpdateSafeSimulation(osKernelGetTickCount());

        /* FIX 3: drive the real LEDs (only when something changes) */
        {
            static int shown = -1;
            int want = safe_mode ? (simulated_red_on ? 100 : 101) : (int)simulated_phase;

            if (want != shown)
            {
                shown = want;

                if (safe_mode)
                {
                    /* link down or not yet recovered: all reds flashing */
                    HAL_GPIO_WritePin(GPIOE,
                        NORTH_RED_Pin | NORTH_YELLOW_Pin | NORTH_GREEN_Pin |
                        SOUTH_RED_Pin | SOUTH_YELLOW_Pin | SOUTH_GREEN_Pin |
                        EAST_RED_Pin | EAST_YELLOW_Pin | EAST_GREEN_Pin |
                        WEST_RED_Pin | WEST_YELLOW_Pin | WEST_GREEN_Pin,
                        GPIO_PIN_RESET);

                    if (simulated_red_on)
                        HAL_GPIO_WritePin(GPIOE,
                            NORTH_RED_Pin | SOUTH_RED_Pin | EAST_RED_Pin | WEST_RED_Pin,
                            GPIO_PIN_SET);
                }
                else
                {
                    /* phase numbers match: 0 all red, 1 NS green, 2 NS yellow, 3 EW green, 4 EW yellow */
                    intersectionState = (IntersectionState)simulated_phase;
                    UpdateIntersectionLEDs();
                }
            }
        }

        osDelay(1);
    }


  /* USER CODE END 5 */
}

/**
  * @brief  This function is executed in case of error occurrence.
  * @retval None
  */
void Error_Handler(void)
{
  /* USER CODE BEGIN Error_Handler_Debug */
  /* User can add his own implementation to report the HAL error return state */
  __disable_irq();
  while (1)
  {
  }
  /* USER CODE END Error_Handler_Debug */
}
#ifdef USE_FULL_ASSERT
/**
  * @brief  Reports the name of the source file and the source line number
  *         where the assert_param error has occurred.
  * @param  file: pointer to the source file name
  * @param  line: assert_param error line source number
  * @retval None
  */
void assert_failed(uint8_t *file, uint32_t line)
{
  /* USER CODE BEGIN 6 */
  /* User can add his own implementation to report the file name and line number,
     ex: printf("Wrong parameters value: file %s on line %d\r\n", file, line) */
  /* USER CODE END 6 */
}
#endif /* USE_FULL_ASSERT */
