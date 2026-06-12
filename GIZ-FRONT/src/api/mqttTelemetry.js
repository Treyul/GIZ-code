import mqtt from 'mqtt'

const toNumberOrNull = (value) => {
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}

const extractRawMetreValue = (payloadText) => {
  if (!payloadText) return null
  const match = payloadText.match(/"metre"\s*:\s*("([^"]+)"|(\d+))/)
  if (!match) return null
  return match[2] || match[3] || null
}

const normalizeBrokerUrl = (rawUrl) => {
  if (!rawUrl) return ''
  if (rawUrl.startsWith('ws://') || rawUrl.startsWith('wss://')) return rawUrl
  return `wss://${rawUrl}`
}

const resolveTopic = (template, meterId) => {
  if (!template || !meterId) return ''
  if (template.includes('{meterId}')) {
    return template.replaceAll('{meterId}', String(meterId))
  }
  return template
}

const isPowerTopic = (topic) => topic?.includes('power')

const isEnvTopic = (topic) => topic?.includes('env')

const buildBrokerConnectionConfig = () => {
  const brokerUrl = normalizeBrokerUrl(import.meta.env.VITE_MQTT_BROKER_URL) || buildBrokerUrlFromParts()
  const username = import.meta.env.VITE_MQTT_USERNAME
  const password = import.meta.env.VITE_MQTT_PASSWORD
  const clientIdPrefix = import.meta.env.VITE_MQTT_CLIENT_ID_PREFIX || 'smart-energy-frontend'

  return {
    brokerUrl,
    username,
    password,
    clientIdPrefix,
  }
}

const buildBrokerUrlFromParts = () => {
  const host = import.meta.env.VITE_MQTT_HOST
  const port = import.meta.env.VITE_MQTT_PORT
  const path = import.meta.env.VITE_MQTT_PATH
  const scheme = import.meta.env.VITE_MQTT_SCHEME || 'wss'

  if (!host || !port || !path) {
    return ''
  }

  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  return `${scheme}://${host}:${port}${normalizedPath}`
}

export const getTelemetryMqttConfig = (meterId) => {
  const { brokerUrl, username, password, clientIdPrefix } = buildBrokerConnectionConfig()
  const telemetryTopicTemplate = import.meta.env.VITE_MQTT_TELEMETRY_TOPIC
  const powerTopicTemplate = import.meta.env.VITE_MQTT_POWER_TOPIC
  const envTopicTemplate = import.meta.env.VITE_MQTT_ENV_TOPIC

  return {
    brokerUrl,
    username,
    password,
    topics: [
      resolveTopic(telemetryTopicTemplate, meterId),
      resolveTopic(powerTopicTemplate, meterId),
      resolveTopic(envTopicTemplate, meterId),
    ].filter(Boolean),
    clientIdPrefix,
  }
}

export const createTelemetryMqttClient = ({ meterId, meterIdentifiers = [], onTelemetry, onStatus, onError }) => {
  const { brokerUrl, username, password, topics, clientIdPrefix } = getTelemetryMqttConfig(meterId)

  if (!brokerUrl || !username || !password || topics.length === 0) {
    onStatus?.({
      state: 'disabled',
      message:
        'MQTT is not configured. Set VITE_MQTT_BROKER_URL or VITE_MQTT_HOST, VITE_MQTT_PORT, VITE_MQTT_PATH, VITE_MQTT_USERNAME, VITE_MQTT_PASSWORD, plus at least one of VITE_MQTT_TELEMETRY_TOPIC, VITE_MQTT_POWER_TOPIC, or VITE_MQTT_ENV_TOPIC.',
    })
    return () => {}
  }

  const randomSuffix = Math.random().toString(16).slice(2, 10)

  const client = mqtt.connect(brokerUrl, {
    username,
    password,
    clean: true,
    reconnectPeriod: 3000,
    connectTimeout: 30000,
    keepalive: 60,
    clientId: `${clientIdPrefix}-${meterId}-${randomSuffix}`,
  })

  onStatus?.({ state: 'connecting', message: `Connecting to topics ${topics.join(', ')}` })

  client.on('connect', () => {
    client.subscribe(topics, { qos: 1 }, (error) => {
      if (error) {
        onStatus?.({ state: 'error', message: 'Connected, but failed to subscribe to telemetry topic.' })
        onError?.(error)
        return
      }
      onStatus?.({ state: 'connected', message: `Live telemetry active on ${topics.join(', ')}` })
    })
  })

  client.on('reconnect', () => {
    onStatus?.({ state: 'reconnecting', message: 'Reconnecting to MQTT broker...' })
  })

  client.on('close', () => {
    onStatus?.({ state: 'disconnected', message: 'MQTT connection closed.' })
  })

  client.on('error', (error) => {
    onStatus?.({ state: 'error', message: 'MQTT connection error.' })
    onError?.(error)
  })

  client.on('message', (topic, payloadBuffer) => {
    try {
      const payloadText = payloadBuffer.toString()
      const payload = JSON.parse(payloadText)
      const rawMetre = extractRawMetreValue(payloadText)
      const incomingMeterId =
        isPowerTopic(topic)
          ? rawMetre || payload.metre
          : isEnvTopic(topic)
            ? rawMetre || payload.metre
          : rawMetre || payload.meter_id || payload.meter || payload.meterId || payload.metre
      const acceptedIdentifiers = [meterId, ...meterIdentifiers]
        .filter(Boolean)
        .map((value) => String(value))

      if (incomingMeterId && !acceptedIdentifiers.includes(String(incomingMeterId))) {
        return
      }

      const timestamp = payload.server_timestamp || payload.timestamp || payload.ts || new Date().toISOString()
      const normalizedMetre = incomingMeterId !== undefined && incomingMeterId !== null ? String(incomingMeterId) : null

      const parsedVoltage = isPowerTopic(topic)
        ? toNumberOrNull(payload.voltage)
        : toNumberOrNull(payload.voltage ?? payload.v)
      const parsedCurrent = isPowerTopic(topic)
        ? toNumberOrNull(payload.current)
        : toNumberOrNull(payload.current ?? payload.i)
      const parsedTemperature = isEnvTopic(topic)
        ? toNumberOrNull(payload.temp)
        : toNumberOrNull(payload.temperature ?? payload.temp)
      const parsedHumidity = toNumberOrNull(payload.humidity)
      const parsedPressure = toNumberOrNull(payload.pressure)

      if (isPowerTopic(topic) && normalizedMetre === null) {
        return
      }

      if (isPowerTopic(topic) && parsedVoltage === null && parsedCurrent === null) {
        return
      }

      if (isEnvTopic(topic) && normalizedMetre === null) {
        return
      }

      if (isEnvTopic(topic) && parsedTemperature === null && parsedHumidity === null && parsedPressure === null) {
        return
      }

      onTelemetry?.({
        id: payload.id || `mqtt-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`,
        server_timestamp: timestamp,
        voltage: parsedVoltage,
        current: parsedCurrent,
        power: toNumberOrNull(payload.power ?? payload.p),
        energy: toNumberOrNull(payload.energy ?? payload.e),
        temperature: parsedTemperature,
        humidity: parsedHumidity,
        pressure: parsedPressure,
        metre: normalizedMetre,
        topic,
        source: isPowerTopic(topic) ? 'power' : isEnvTopic(topic) ? 'env' : 'mqtt',
      })
    } catch (error) {
      onError?.(error)
    }
  })

  return () => {
    try {
      if (client.connected && topics.length > 0) {
        client.unsubscribe(topics)
      }
      client.end(true)
    } catch (error) {
      onError?.(error)
    }
  }
}
