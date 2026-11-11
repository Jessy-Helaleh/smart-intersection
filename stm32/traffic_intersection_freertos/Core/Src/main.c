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

/* Private includes ----------------------------------------------------------*/
/* USER CODE BEGIN Includes */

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

UART_HandleTypeDef huart3;

/* USER CODE BEGIN PV */
uint8_t rx_byte;
volatile uint8_t received_command = 0;
#define TL_FRAME_SIZE 57

uint8_t tl_frame[TL_FRAME_SIZE];

volatile uint8_t tl_frame_ready = 0;
volatile uint8_t tl_index = 0;
/* USER CODE END PV */

/* Private function prototypes -----------------------------------------------*/
void SystemClock_Config(void);
static void MX_GPIO_Init(void);
static void MX_ICACHE_Init(void);
static void MX_USART3_UART_Init(void);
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
  MX_USART3_UART_Init();
  /* USER CODE BEGIN 2 */
  uint8_t startup_msg[] = "STM32_UART_READY\r\n";

  HAL_UART_Transmit(
      &huart3,
      startup_msg,
      sizeof(startup_msg) - 1,
      100
  );
  /* USER CODE END 2 */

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
  HAL_UART_Receive_IT(&huart3, &rx_byte, 1);
  /* Infinite loop */
  /* USER CODE BEGIN WHILE */

  /* USER CODE BEGIN WHILE */
  while (1)
  {
	  // Keep the traffic-light GPIO outputs
	    UpdateIntersectionLEDs();

	    // UART test: a complete 57-byte buffer was received
	    if (tl_frame_ready == 1)
	    {
	        BSP_LED_Toggle(LED_GREEN);

	        // Temporary UART test response
	        uint8_t test_reply[] = "STM32_RECEIVED\r\n";

	        HAL_UART_Transmit(
	            &huart3,
	            test_reply,
	            sizeof(test_reply) - 1,
	            100
	        );

	        tl_frame_ready = 0;
	    }
	    static uint32_t lastBlink = 0;

	    if (HAL_GetTick() - lastBlink >= 1000)
	    {
	        lastBlink = HAL_GetTick();
	        BSP_LED_Toggle(LED_BLUE);
	    }
	    HAL_Delay(10);
//	  if (received_command != 0)
//	  {
//	      uint8_t command;
//
//	      __disable_irq();
//	      command = received_command;
//	      received_command = 0;
//	      __enable_irq();
//
//	      switch (command)
//	      {
//	          case 'N':
//	              intersectionState = NS_GREEN;
//	              break;
//
//	          case 'E':
//	              intersectionState = EW_GREEN;
//	              break;
//
//	          case 'A':
//	              intersectionState = ALL_RED;
//	              break;
//
//	          default:
//	              break;
//	      }
//
//	      intersectionStartTime = HAL_GetTick();
//	  }
//      uint32_t currentTime = HAL_GetTick();
//
//      if (currentTime - intersectionStartTime >= intersectionDuration)
//      {
//          intersectionStartTime = currentTime;
//
//          switch (intersectionState)
//          {
//              case ALL_RED:
//                  if (nextDirectionNS)
//                  {
//                      intersectionState = NS_GREEN;
//                  }
//                  else
//                  {
//                      intersectionState = EW_GREEN;
//                  }
//                  intersectionDuration = 5000;
//                  break;
//
//              case NS_GREEN:
//                  intersectionState = NS_YELLOW;
//                  intersectionDuration = 2000;
//                  break;
//
//              case NS_YELLOW:
//                  intersectionState = ALL_RED;
//                  intersectionDuration = 2000;
//                  nextDirectionNS = 0;
//                  break;
//
//              case EW_GREEN:
//                  intersectionState = EW_YELLOW;
//                  intersectionDuration = 2000;
//                  break;
//
//              case EW_YELLOW:
//                  intersectionState = ALL_RED;
//                  intersectionDuration = 2000;
//                  nextDirectionNS = 1;
//                  break;
//
//              default:
//                  intersectionState = ALL_RED;
//                  intersectionDuration = 2000;
//                  break;
//          }
//      }

//      UpdateIntersectionLEDs();
//      BSP_LED_Off(LED_GREEN);
//      BSP_LED_Off(LED_BLUE);
//      BSP_LED_Off(LED_RED);
//
//      if (intersectionState == ALL_RED)
//      {
//          BSP_LED_On(LED_RED);
//      }
//      else if (intersectionState == NS_GREEN ||
//               intersectionState == EW_GREEN)
//      {
//          BSP_LED_On(LED_GREEN);
//      }
//      else
//      {
//          BSP_LED_On(LED_BLUE);
//      }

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
  * @brief USART3 Initialization Function
  * @param None
  * @retval None
  */
static void MX_USART3_UART_Init(void)
{

  /* USER CODE BEGIN USART3_Init 0 */

  /* USER CODE END USART3_Init 0 */

  /* USER CODE BEGIN USART3_Init 1 */

  /* USER CODE END USART3_Init 1 */
  huart3.Instance = USART3;
  huart3.Init.BaudRate = 115200;
  huart3.Init.WordLength = UART_WORDLENGTH_8B;
  huart3.Init.StopBits = UART_STOPBITS_1;
  huart3.Init.Parity = UART_PARITY_NONE;
  huart3.Init.Mode = UART_MODE_TX_RX;
  huart3.Init.HwFlowCtl = UART_HWCONTROL_NONE;
  huart3.Init.OverSampling = UART_OVERSAMPLING_16;
  huart3.Init.OneBitSampling = UART_ONE_BIT_SAMPLE_DISABLE;
  huart3.Init.ClockPrescaler = UART_PRESCALER_DIV1;
  huart3.AdvancedInit.AdvFeatureInit = UART_ADVFEATURE_NO_INIT;
  if (HAL_UART_Init(&huart3) != HAL_OK)
  {
    Error_Handler();
  }
  if (HAL_UARTEx_SetTxFifoThreshold(&huart3, UART_TXFIFO_THRESHOLD_1_8) != HAL_OK)
  {
    Error_Handler();
  }
  if (HAL_UARTEx_SetRxFifoThreshold(&huart3, UART_RXFIFO_THRESHOLD_1_8) != HAL_OK)
  {
    Error_Handler();
  }
  if (HAL_UARTEx_DisableFifoMode(&huart3) != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE BEGIN USART3_Init 2 */

  /* USER CODE END USART3_Init 2 */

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
  __HAL_RCC_GPIOB_CLK_ENABLE();
  __HAL_RCC_GPIOA_CLK_ENABLE();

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

  /* USER CODE BEGIN MX_GPIO_Init_2 */

  /* USER CODE END MX_GPIO_Init_2 */
}

/* USER CODE BEGIN 4 */
void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
    if (huart->Instance == USART3)
    {
        if (tl_frame_ready == 0)
        {
            tl_frame[tl_index] = rx_byte;
            tl_index++;

            if (tl_index >= TL_FRAME_SIZE)
            {
                tl_index = 0;
                tl_frame_ready = 1;
            }
        }

        HAL_UART_Receive_IT(&huart3, &rx_byte, 1);
    }
}
/* USER CODE END 4 */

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
