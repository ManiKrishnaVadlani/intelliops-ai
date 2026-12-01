// @vitest-environment jsdom
import {cleanup, render, screen} from '@testing-library/react'
import {afterEach, expect, test} from 'vitest'
import QueryState from './QueryState'

afterEach(cleanup)
test('announces loading and then the request error',()=>{
  const view=render(<QueryState pending error={null}/>)
  expect(screen.getByRole('status').textContent).toContain('Loading')
  view.rerender(<QueryState pending={false} error={new Error('Workspace unavailable')}/>)
  expect(screen.queryByRole('status')).toBeNull()
  expect(screen.getByRole('alert').textContent).toBe('Workspace unavailable')
})
test('renders no announcement after a successful request',()=>{
  render(<QueryState pending={false} error={null}/>)
  expect(screen.queryByRole('status')).toBeNull()
  expect(screen.queryByRole('alert')).toBeNull()
})
