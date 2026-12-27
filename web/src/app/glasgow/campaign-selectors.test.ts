import { describe, expect, it } from 'vitest'
import {
  ELECTION_URL,
  listCampaignPromises,
  selectCampaignPhase,
  selectNextElectionMilestone,
  summarizeNominationRequirements,
} from './campaign-selectors'

describe('Glasgow campaign-selectors', () => {
  it('classifies all five 2027 Rector election phases and rejects malformed timestamps', () => {
    expect(selectCampaignPhase('2026-12-27T22:00:00Z')).toBe('pre-nominations')
    expect(selectCampaignPhase('2027-01-13T10:00:00Z')).toBe('nominations-open')
    expect(selectCampaignPhase('2027-02-03T12:00:00Z')).toBe('awaiting-ballot')
    expect(selectCampaignPhase('2027-03-18T09:00:00Z')).toBe('voting-open')
    expect(selectCampaignPhase('2027-03-19T16:00:00Z')).toBe('election-closed')

    expect(selectCampaignPhase('2027-02-29T10:00:00Z')).toBeUndefined()
    expect(selectCampaignPhase('not-a-date')).toBeUndefined()
  })

  it('finds next election milestone and summarizes 2024 nomination signature requirements', () => {
    const next = selectNextElectionMilestone('2026-12-27T22:00:00Z')
    expect(next?.at).toBe('2027-01-13T10:00Z')
    expect(selectNextElectionMilestone('2027-04-01T00:00:00Z')).toBeNull()

    expect(summarizeNominationRequirements()).toEqual({
      proposersRequired: 2,
      sponsorsRequired: 40,
      totalStudentSignatures: 42,
      maxCandidatesPerStudent: 1,
    })
    expect(listCampaignPromises()).toHaveLength(4)
    expect(ELECTION_URL).toContain('gla.ac.uk')
  })
})
