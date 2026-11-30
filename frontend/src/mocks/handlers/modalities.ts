import { http, HttpResponse } from 'msw'
import modalitiesData from '../fixtures/modalities.json'

export const modalityHandlers = [
  http.get('*/modalities', () => {
    return HttpResponse.json(modalitiesData)
  }),
  // The served session icons: none beyond the build's own in the mock.
  http.get('*/icons', () => {
    return HttpResponse.json({ version: 2, box: 100, icons: [] })
  }),
]
