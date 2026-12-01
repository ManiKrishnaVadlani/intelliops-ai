import {expect,test} from '@playwright/test'

test('opens the live retail demo and changes the forecast horizon',async({page})=>{
  await page.goto('/')
  await expect(page.getByRole('heading',{name:'Retail overview'})).toBeVisible()
  await expect(page.getByText('2,352')).toBeVisible()
  await page.getByRole('link',{name:'Forecasts'}).click()
  await expect(page.getByRole('heading',{name:'Demand forecasts'})).toBeVisible()
  await expect(page.getByLabel('Product and store').locator('option')).toHaveCount(12)
  const forecast=page.waitForResponse(response=>response.url().includes('horizon=14') && response.ok())
  await page.getByLabel('Forecast horizon').selectOption('14')
  const response=await forecast
  expect((await response.json()).points).toHaveLength(14)
  await page.getByRole('link',{name:'Inventory',exact:true}).click()
  await expect(page.getByRole('table')).toBeVisible()
})
